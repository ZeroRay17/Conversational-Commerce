"""
Structured telemetry for production observability.

Provides:
- Request IDs for tracing requests across modules
- Thread-safe in-memory metrics (counters + histograms)
- Structured logging with JSON-friendly fields
- LLM usage tracking (count, cost estimate, fallback rate)
- /api/metrics endpoint exposes everything for dashboards

No external dependencies — keeps the deploy simple. For production scale
(multi-worker), swap this for prometheus_client with the same interfaces.
"""

from __future__ import annotations

import json
import logging
import threading
import time
import uuid
from collections import Counter, defaultdict, deque
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Iterator

log = logging.getLogger("telemetry")

# ═══════════════════════════════════════════════════════════════════
#  Cost estimates (USD) — updated 2025, gpt-4o-mini pricing
# ═══════════════════════════════════════════════════════════════════

COST_PER_1K_INPUT_TOKENS = 0.00015   # $0.15 / 1M tokens
COST_PER_1K_OUTPUT_TOKENS = 0.00060  # $0.60 / 1M tokens


# ═══════════════════════════════════════════════════════════════════
#  Metrics store (thread-safe, in-memory)
# ═══════════════════════════════════════════════════════════════════


class _MetricsStore:
    """
    Thread-safe metrics store with counters and bounded histograms.
    Histograms keep the last N samples for percentile calculation.
    """

    HISTOGRAM_MAX = 1000  # keep last 1k samples per metric

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counters: Counter[str] = Counter()
        self._histograms: dict[str, deque[float]] = defaultdict(
            lambda: deque(maxlen=self.HISTOGRAM_MAX)
        )
        self._start_time = time.time()

    # ── Counters ──────────────────────────────────────────────────

    def incr(self, name: str, value: int = 1, **tags: Any) -> None:
        key = self._tagged_key(name, tags)
        with self._lock:
            self._counters[key] += value

    def get_counter(self, name: str, **tags: Any) -> int:
        key = self._tagged_key(name, tags)
        with self._lock:
            return self._counters.get(key, 0)

    # ── Histograms ────────────────────────────────────────────────

    def observe(self, name: str, value: float, **tags: Any) -> None:
        key = self._tagged_key(name, tags)
        with self._lock:
            self._histograms[key].append(value)

    def histogram_stats(self, name: str, **tags: Any) -> dict[str, float]:
        key = self._tagged_key(name, tags)
        with self._lock:
            samples = list(self._histograms.get(key, []))
        return _percentiles(samples)

    # ── Export (for /api/metrics) ─────────────────────────────────

    def snapshot(self) -> dict[str, Any]:
        """Full metrics dump for inspection."""
        with self._lock:
            counters = dict(self._counters)
            hist_stats = {
                k: _percentiles(list(v)) for k, v in self._histograms.items()
            }
            uptime = round(time.time() - self._start_time, 1)

        # LLM-specific derived metrics
        llm_calls = sum(v for k, v in counters.items() if k.startswith("llm.calls"))
        llm_failures = sum(
            v for k, v in counters.items() if k.startswith("llm.failures")
        )
        total_requests = sum(
            v for k, v in counters.items() if k.startswith("request.total")
        )
        # Count requests that resolved without LLM
        local_only = sum(
            v for k, v in counters.items() if k.startswith("route.resolved_local")
        )
        # Count escalations to LLM
        llm_escalations = sum(
            v for k, v in counters.items() if k.startswith("route.used_llm")
        )

        local_resolution_rate = (
            round(local_only / total_requests, 3) if total_requests else 0.0
        )
        llm_failure_rate = (
            round(llm_failures / llm_calls, 3) if llm_calls else 0.0
        )

        return {
            "uptime_seconds": uptime,
            "counters": counters,
            "histograms": hist_stats,
            "derived": {
                "total_requests": total_requests,
                "llm_calls": llm_calls,
                "llm_failures": llm_failures,
                "llm_failure_rate": llm_failure_rate,
                "local_only": local_only,
                "llm_escalations": llm_escalations,
                "local_resolution_rate": local_resolution_rate,
            },
        }

    def reset(self) -> None:
        """Clear all metrics (for tests)."""
        with self._lock:
            self._counters.clear()
            self._histograms.clear()
            self._start_time = time.time()

    @staticmethod
    def _tagged_key(name: str, tags: dict[str, Any]) -> str:
        if not tags:
            return name
        tag_str = ",".join(f"{k}={v}" for k, v in sorted(tags.items()))
        return f"{name}|{tag_str}"


def _percentiles(samples: list[float]) -> dict[str, float]:
    """Return count + p50/p95/p99 for a list of samples."""
    if not samples:
        return {"count": 0, "p50": 0, "p95": 0, "p99": 0, "avg": 0}
    sorted_s = sorted(samples)
    n = len(sorted_s)

    def pct(p: float) -> float:
        idx = min(int(p * n), n - 1)
        return round(sorted_s[idx], 2)

    return {
        "count": n,
        "p50": pct(0.50),
        "p95": pct(0.95),
        "p99": pct(0.99),
        "avg": round(sum(sorted_s) / n, 2),
        "max": round(sorted_s[-1], 2),
    }


# ── Global singleton ─────────────────────────────────────────────────

metrics = _MetricsStore()


# ═══════════════════════════════════════════════════════════════════
#  Request context (request_id for tracing)
# ═══════════════════════════════════════════════════════════════════


_local = threading.local()


def new_request_id() -> str:
    """Generate a short request ID."""
    return uuid.uuid4().hex[:12]


def set_request_id(rid: str) -> None:
    _local.request_id = rid


def get_request_id() -> str:
    return getattr(_local, "request_id", "-")


# ═══════════════════════════════════════════════════════════════════
#  Structured logging helpers
# ═══════════════════════════════════════════════════════════════════


def log_event(level: str, event: str, **fields: Any) -> None:
    """
    Log a structured event as JSON-friendly key=value pairs.
    Includes request_id automatically.
    """
    rid = get_request_id()
    parts = [f"rid={rid}", f"event={event}"]
    for k, v in fields.items():
        if v is None:
            continue
        if isinstance(v, str) and " " in v:
            v = f'"{v}"'
        parts.append(f"{k}={v}")

    msg = " ".join(parts)
    getattr(log, level)(msg) if hasattr(log, level) else log.info(msg)


def log_info(event: str, **fields: Any) -> None:
    log_event("info", event, **fields)


def log_warn(event: str, **fields: Any) -> None:
    log_event("warning", event, **fields)


def log_error(event: str, **fields: Any) -> None:
    log_event("error", event, **fields)


# ═══════════════════════════════════════════════════════════════════
#  Timing helpers
# ═══════════════════════════════════════════════════════════════════


@contextmanager
def timed(metric_name: str, **tags: Any) -> Iterator[dict[str, float]]:
    """
    Context manager that records elapsed time to a histogram metric.

    Usage:
        with timed("api.chat.extract_ms", strategy="local") as t:
            ...
        print(t["ms"])
    """
    result: dict[str, float] = {"ms": 0.0}
    start = time.perf_counter()
    try:
        yield result
    finally:
        ms = round((time.perf_counter() - start) * 1000, 2)
        result["ms"] = ms
        metrics.observe(metric_name, ms, **tags)


# ═══════════════════════════════════════════════════════════════════
#  LLM-specific telemetry
# ═══════════════════════════════════════════════════════════════════


@dataclass
class LLMCallRecord:
    """Metadata of a single LLM call for audit log."""
    endpoint: str          # e.g. "chat_extract", "chat_format", "gift_extract"
    model: str
    duration_ms: float
    input_tokens: int = 0
    output_tokens: int = 0
    cached: bool = False
    error: str | None = None
    cost_usd: float = field(init=False)

    def __post_init__(self) -> None:
        self.cost_usd = round(
            (self.input_tokens / 1000) * COST_PER_1K_INPUT_TOKENS
            + (self.output_tokens / 1000) * COST_PER_1K_OUTPUT_TOKENS,
            6,
        )


_llm_log: deque[dict] = deque(maxlen=500)  # last 500 calls for inspection
_llm_log_lock = threading.Lock()


def record_llm_call(record: LLMCallRecord) -> None:
    """Record an LLM call in counters, histograms, and the audit log."""
    metrics.incr("llm.calls", endpoint=record.endpoint)
    metrics.observe(f"llm.latency_ms", record.duration_ms, endpoint=record.endpoint)
    metrics.incr("llm.tokens_in", record.input_tokens, endpoint=record.endpoint)
    metrics.incr("llm.tokens_out", record.output_tokens, endpoint=record.endpoint)

    if record.error:
        metrics.incr("llm.failures", endpoint=record.endpoint)

    with _llm_log_lock:
        _llm_log.append({
            "ts": time.time(),
            "rid": get_request_id(),
            "endpoint": record.endpoint,
            "model": record.model,
            "ms": record.duration_ms,
            "tokens_in": record.input_tokens,
            "tokens_out": record.output_tokens,
            "cost_usd": record.cost_usd,
            "error": record.error,
            "cached": record.cached,
        })

    log_info(
        "llm_call",
        endpoint=record.endpoint,
        model=record.model,
        ms=record.duration_ms,
        tokens_in=record.input_tokens,
        tokens_out=record.output_tokens,
        cost_usd=record.cost_usd,
        error=record.error or "-",
    )


def record_route_decision(
    decision: str,
    *,
    endpoint: str,
    confidence: float,
    used_llm: bool,
) -> None:
    """Record a router decision for audit.

    Increments:
      - request.total (endpoint tag)
      - route.{decision} (endpoint tag) — exactly one per call
      - route.confidence histogram
      - route.used_llm OR route.resolved_local (never both)
    """
    metrics.incr("request.total", endpoint=endpoint)
    metrics.incr(f"route.{decision}", endpoint=endpoint)
    metrics.observe("route.confidence", confidence, endpoint=endpoint)
    # Use a distinct counter name that won't collide with route.local_only
    # (which is the decision name itself)
    if used_llm:
        metrics.incr("route.used_llm", endpoint=endpoint)
    else:
        metrics.incr("route.resolved_local", endpoint=endpoint)


def recent_llm_calls(limit: int = 50) -> list[dict]:
    """Return the N most recent LLM calls (for /api/metrics)."""
    with _llm_log_lock:
        return list(_llm_log)[-limit:]
