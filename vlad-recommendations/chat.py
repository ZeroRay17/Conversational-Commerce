"""
OpenAI wrapper with production safety features.

Design:
- Lazy client initialization (no crash if OPENAI_API_KEY missing)
- Explicit timeout on every call (no worker hang)
- Circuit breaker: after N failures, stop calling for M seconds
- LRU extract_profile cache (OrderedDict, no memory leak)
- Minimized prompts to reduce tokens and cost
- Full telemetry on every call (record_llm_call)
- Separated extract_profile_llm and format_response_llm so they can be
  gated independently by feature flags
"""

from __future__ import annotations

import hashlib
import json
import logging
import threading
import time
from collections import OrderedDict
from typing import Any

from config import (
    OPENAI_API_KEY,
    OPENAI_MODEL,
    EXTRACT_CACHE_MAX,
    LLM_TIMEOUT_SECONDS,
    LLM_CIRCUIT_FAILURES,
    LLM_CIRCUIT_RESET_SECONDS,
)
from telemetry import record_llm_call, LLMCallRecord
from utils import normalize_text, elapsed_ms

log = logging.getLogger(__name__)


class LLMUnavailable(RuntimeError):
    """Raised when LLM is blocked (no key, circuit open, timeout)."""


class LLMCircuitOpen(LLMUnavailable):
    """Circuit breaker is open; caller should fall back to local logic."""


# ═══════════════════════════════════════════════════════════════════
#  Circuit breaker (thread-safe)
# ═══════════════════════════════════════════════════════════════════


class _CircuitBreaker:
    """
    Simple half-open circuit breaker.

    State:
      CLOSED: calls pass through
      OPEN: calls fail fast until reset_seconds elapsed, then HALF_OPEN
      HALF_OPEN: next call decides (success -> CLOSED, failure -> OPEN)
    """

    def __init__(self, max_failures: int, reset_seconds: float) -> None:
        self.max_failures = max_failures
        self.reset_seconds = reset_seconds
        self._failures = 0
        self._opened_at: float | None = None
        self._lock = threading.Lock()

    def allow(self) -> bool:
        with self._lock:
            if self._opened_at is None:
                return True
            # Check if reset window passed → half-open
            elapsed = time.time() - self._opened_at
            if elapsed >= self.reset_seconds:
                return True  # half-open: one call allowed
            return False

    def record_success(self) -> None:
        with self._lock:
            self._failures = 0
            self._opened_at = None

    def record_failure(self) -> None:
        with self._lock:
            self._failures += 1
            if self._failures >= self.max_failures:
                self._opened_at = time.time()

    def state(self) -> dict[str, Any]:
        with self._lock:
            if self._opened_at is None:
                s = "closed"
            elif time.time() - self._opened_at >= self.reset_seconds:
                s = "half_open"
            else:
                s = "open"
            return {
                "state": s,
                "failures": self._failures,
                "max_failures": self.max_failures,
                "reset_seconds": self.reset_seconds,
            }


_breaker = _CircuitBreaker(
    max_failures=LLM_CIRCUIT_FAILURES,
    reset_seconds=LLM_CIRCUIT_RESET_SECONDS,
)


def circuit_state() -> dict[str, Any]:
    """Expose circuit state for /api/health."""
    return _breaker.state()


# ═══════════════════════════════════════════════════════════════════
#  Lazy OpenAI client
# ═══════════════════════════════════════════════════════════════════

_client = None
_client_lock = threading.Lock()


def _get_client():
    """Initialize OpenAI client on first use. Raises LLMUnavailable if no key."""
    global _client
    if _client is not None:
        return _client
    if not OPENAI_API_KEY:
        raise LLMUnavailable("OPENAI_API_KEY not configured")
    with _client_lock:
        if _client is None:
            from openai import OpenAI
            _client = OpenAI(
                api_key=OPENAI_API_KEY,
                timeout=LLM_TIMEOUT_SECONDS,
                max_retries=0,  # we handle retries at circuit-breaker level
            )
    return _client


def _check_breaker() -> None:
    if not _breaker.allow():
        raise LLMCircuitOpen(
            f"LLM circuit breaker is open "
            f"(failures={_breaker.state()['failures']})"
        )


# ═══════════════════════════════════════════════════════════════════
#  Category cache (for minimal prompt)
# ═══════════════════════════════════════════════════════════════════

_dynamic_cats_cache: list[str] | None = None


def _get_catalog_categories(top_n: int = 20) -> list[str]:
    """Return top catalog categories (cached for process lifetime)."""
    global _dynamic_cats_cache
    if _dynamic_cats_cache is not None:
        return _dynamic_cats_cache[:top_n]
    try:
        from data_store import get_store
        cats = get_store().categories_with_counts(top_n=top_n)
        _dynamic_cats_cache = [c["name"] for c in cats if c.get("name")]
    except Exception:
        _dynamic_cats_cache = [
            "Brinquedos", "Infantil", "Bebê", "Bebidas", "Calçados",
            "Acessórios", "Esportivo", "Roupas", "Camisetas", "Cozinha",
            "Masculino", "Feminino", "Presente", "Perfumaria", "Alimentos",
        ]
    return _dynamic_cats_cache[:top_n]


# ═══════════════════════════════════════════════════════════════════
#  LRU extract-profile cache
# ═══════════════════════════════════════════════════════════════════

_extract_cache: OrderedDict[str, dict] = OrderedDict()
_extract_lock = threading.Lock()
_cache_stats_data: dict[str, int] = {"hits": 0, "misses": 0, "evictions": 0}


def _cache_key(text: str) -> str:
    return hashlib.md5(normalize_text(text).encode()).hexdigest()


def _cache_get(key: str) -> dict | None:
    with _extract_lock:
        if key in _extract_cache:
            _extract_cache.move_to_end(key)
            _cache_stats_data["hits"] += 1
            return dict(_extract_cache[key])
        _cache_stats_data["misses"] += 1
        return None


def _cache_put(key: str, value: dict) -> None:
    with _extract_lock:
        _extract_cache[key] = value
        _extract_cache.move_to_end(key)
        while len(_extract_cache) > EXTRACT_CACHE_MAX:
            _extract_cache.popitem(last=False)
            _cache_stats_data["evictions"] += 1


def cache_stats() -> dict[str, int]:
    """Return extract_profile cache counters."""
    with _extract_lock:
        return dict(_cache_stats_data)


# ═══════════════════════════════════════════════════════════════════
#  Minimal extract_profile prompt
# ═══════════════════════════════════════════════════════════════════

# Drastically reduced from ~600 tokens to ~180 tokens.
# Only sends top-15 categories (was 25), tighter instructions.
_EXTRACT_SYSTEM_TEMPLATE = (
    "Extraia JSON de consulta de presente brasileira:\n"
    "{{age:int|null, sex:'M'|'F'|null, region:UF|null, "
    "price_max:float|null, category:string|null, query:string}}\n"
    "Categorias validas: {cats}\n"
    "Regras: crianca<=12 -> 'Brinquedos' ou 'Infantil'; vinho/cerveja -> 'Bebidas'; "
    "tenis/sapato -> 'Calcados'; perfume/creme -> 'Perfumaria'. "
    "Query em portugues brasileiro, nunca ingles. JSON only."
)


def extract_profile_llm(user_text: str) -> tuple[dict, float]:
    """
    Use GPT to extract profile. Only called as LLM fallback by intent_router.
    Always check cache first and respects circuit breaker.

    Raises LLMUnavailable if not possible (no key, circuit open, timeout).
    Returns (profile_dict, elapsed_ms).
    """
    key = _cache_key(user_text)
    cached = _cache_get(key)
    if cached is not None:
        # Cache hit — no LLM call, no cost
        record_llm_call(LLMCallRecord(
            endpoint="chat_extract",
            model=OPENAI_MODEL,
            duration_ms=0.0,
            cached=True,
        ))
        return cached, 0.0

    _check_breaker()

    t0 = time.perf_counter()
    cats = ", ".join(f"'{c}'" for c in _get_catalog_categories(top_n=15))
    system_content = _EXTRACT_SYSTEM_TEMPLATE.format(cats=cats)

    try:
        client = _get_client()
        res = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[
                {"role": "system", "content": system_content},
                {"role": "user", "content": user_text[:500]},  # cap input
            ],
            response_format={"type": "json_object"},
            temperature=0.1,
            max_tokens=200,  # extract output is tiny JSON
        )
        data = json.loads(res.choices[0].message.content)
        data["_source"] = "llm"
        ms = elapsed_ms(t0)

        usage = getattr(res, "usage", None)
        record_llm_call(LLMCallRecord(
            endpoint="chat_extract",
            model=OPENAI_MODEL,
            duration_ms=ms,
            input_tokens=usage.prompt_tokens if usage else 0,
            output_tokens=usage.completion_tokens if usage else 0,
        ))

        _cache_put(key, data)
        _breaker.record_success()
        return data, ms
    except Exception as e:
        _breaker.record_failure()
        ms = elapsed_ms(t0)
        record_llm_call(LLMCallRecord(
            endpoint="chat_extract",
            model=OPENAI_MODEL,
            duration_ms=ms,
            error=str(e)[:100],
        ))
        log.warning("extract_profile_llm failed: %s", e)
        raise LLMUnavailable(f"LLM extract failed: {e}") from e


# ═══════════════════════════════════════════════════════════════════
#  Optional LLM response formatter (gated by USE_LLM_CHAT_FORMAT)
# ═══════════════════════════════════════════════════════════════════

# Drastically shorter: was ~400 tokens of system, now ~120.
_FORMAT_SYSTEM_TEMPLATE = (
    "Voce e Vlad Expert, consultor de presentes brasileiro. "
    "Responda em portugues, maximo 120 palavras, markdown. "
    "Mencione top 3 produtos com preco e motivo. Dica final personalizada. "
    "Nunca adulto/inapropriado."
)


def format_response_llm(
    user_text: str,
    products: list[dict],
    profile: dict[str, Any],
    history: list[dict[str, str]] | None = None,
) -> tuple[str, float]:
    """
    LLM-based response formatter. Only use when template is insufficient.
    Respects circuit breaker and telemetry.
    """
    _check_breaker()

    t0 = time.perf_counter()

    # Minimal product context (4 products max, title truncated)
    prod_lines = []
    for i, p in enumerate(products[:4], 1):
        prod = p.get("product", p)
        title = (prod.get("title") or "")[:60]
        price = prod.get("effective_price", 0)
        cat = prod.get("category_name", "")[:20]
        prod_lines.append(f"{i}. {title} | R${price} | {cat}")
    product_context = "\n".join(prod_lines)

    # Minimal profile (only non-null fields)
    profile_bits = []
    if profile.get("age") is not None:
        profile_bits.append(f"idade={profile['age']}")
    if profile.get("sex"):
        profile_bits.append(f"sexo={profile['sex']}")
    if profile.get("category"):
        profile_bits.append(f"cat={profile['category']}")
    if profile.get("price_max"):
        profile_bits.append(f"budget=R${profile['price_max']}")
    profile_str = ", ".join(profile_bits) if profile_bits else "sem perfil"

    system_msg = {
        "role": "system",
        "content": (
            f"{_FORMAT_SYSTEM_TEMPLATE}\n"
            f"Perfil: {profile_str}\n"
            f"Produtos:\n{product_context}"
        ),
    }

    messages: list[dict] = [system_msg]
    if history:
        for entry in history[-4:]:  # reduced from 6 to 4 for fewer tokens
            role = entry.get("role")
            content = entry.get("content")
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content[:300]})
    messages.append({"role": "user", "content": user_text[:300]})

    try:
        client = _get_client()
        res = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=messages,
            temperature=0.7,
            max_tokens=220,  # ~120 words + formatting
        )
        text = res.choices[0].message.content
        ms = elapsed_ms(t0)

        usage = getattr(res, "usage", None)
        record_llm_call(LLMCallRecord(
            endpoint="chat_format",
            model=OPENAI_MODEL,
            duration_ms=ms,
            input_tokens=usage.prompt_tokens if usage else 0,
            output_tokens=usage.completion_tokens if usage else 0,
        ))

        _breaker.record_success()
        return text, ms
    except Exception as e:
        _breaker.record_failure()
        ms = elapsed_ms(t0)
        record_llm_call(LLMCallRecord(
            endpoint="chat_format",
            model=OPENAI_MODEL,
            duration_ms=ms,
            error=str(e)[:100],
        ))
        log.warning("format_response_llm failed: %s", e)
        raise LLMUnavailable(f"LLM format failed: {e}") from e


# ═══════════════════════════════════════════════════════════════════
#  Backward-compat aliases (used by old code paths)
# ═══════════════════════════════════════════════════════════════════

def extract_profile(user_text: str) -> tuple[dict, float]:
    """Backward-compat alias — prefer intent_router.route() instead."""
    return extract_profile_llm(user_text)


def format_response(
    user_text: str,
    products: list,
    profile: dict,
    history: list[dict] | None = None,
) -> tuple[str, float]:
    """Backward-compat alias — prefer response_formatter.format_response_local."""
    return format_response_llm(user_text, products, profile, history)
