"""
API — Conversational Chat (cascade pipeline, LLM as last resort)

Pipeline:
    1. Cache lookup by normalized message
    2. Local intent extraction + confidence router
    3. Catalog search based on extracted intent
    4. If confidence HIGH → local template response, no LLM
    5. If confidence LOW and USE_LLM_CHAT_EXTRACT on → LLM extract + merge
    6. If USE_LLM_CHAT_FORMAT on → LLM format, else template
    7. Cache result

Expected cost reduction:
    - ~80% of queries resolved fully locally (no LLM at all)
    - Of remaining 20%, only extract_profile uses LLM (not format_response)
    - Format LLM is OFF by default (templates are good enough)
"""

from __future__ import annotations

import logging
import time
from collections import OrderedDict
from typing import Any

from flask import Blueprint, Flask, request, jsonify

from config import (
    OPENAI_API_KEY,
    USE_LLM,
    USE_LLM_CHAT_EXTRACT,
    USE_LLM_CHAT_FORMAT,
    LOCAL_HIGH_CONFIDENCE,
    LOCAL_MED_CONFIDENCE,
    CHAT_MESSAGE_MAX_LENGTH,
    CHAT_RESPONSE_CACHE_MAX,
    CHAT_RESPONSE_CACHE_TTL,
)
from data_store import get_store
from recommender import Recommender
from chat import (
    extract_profile_llm,
    format_response_llm,
    cache_stats as llm_cache_stats,
    circuit_state,
    LLMUnavailable,
)
from intent_router import route, RouteDecision, merge_llm_profile
from intent_extractor import intent_to_profile
from response_formatter import (
    format_response_local,
    format_empty,
)
from telemetry import (
    metrics,
    new_request_id,
    set_request_id,
    log_info,
    log_warn,
    timed,
    record_route_decision,
)
from utils import normalize_text, elapsed_ms

log = logging.getLogger(__name__)

bp = Blueprint("chat", __name__)


# ═══════════════════════════════════════════════════════════════════
#  Response cache (hot path: identical queries in short window)
# ═══════════════════════════════════════════════════════════════════

_response_cache: OrderedDict[str, tuple[float, dict]] = OrderedDict()


def _response_cache_get(key: str) -> dict | None:
    if key not in _response_cache:
        return None
    ts, value = _response_cache[key]
    if time.time() - ts > CHAT_RESPONSE_CACHE_TTL:
        del _response_cache[key]
        return None
    _response_cache.move_to_end(key)
    return value


def _response_cache_put(key: str, value: dict) -> None:
    _response_cache[key] = (time.time(), value)
    _response_cache.move_to_end(key)
    while len(_response_cache) > CHAT_RESPONSE_CACHE_MAX:
        _response_cache.popitem(last=False)


# ═══════════════════════════════════════════════════════════════════
#  Recommender init
# ═══════════════════════════════════════════════════════════════════


def _get_rec() -> Recommender:
    if not hasattr(bp, "_rec"):
        bp._rec = Recommender(get_store())
    return bp._rec


# ═══════════════════════════════════════════════════════════════════
#  Search helper: use extracted profile to fetch products
# ═══════════════════════════════════════════════════════════════════


def _search_with_profile(
    message: str,
    profile: dict[str, Any],
    rec: Recommender,
) -> tuple[list[dict], dict[str, float]]:
    """
    Execute the catalog search based on extracted profile.
    Returns (products, stage_timings).
    """
    timings: dict[str, float] = {}
    results: list[dict] = []
    seen_ids: set[str] = set()

    # Strategy: prefer category lookup (O(1)) over full-text search (O(n))
    # Only do full-text search if no strong category signal.
    category = profile.get("category")
    categories = []
    if category:
        categories.append(category)

    age = profile.get("age") or 25
    if age <= 12:
        for c in ("Brinquedos", "Infantil", "Bebê"):
            if c not in categories:
                categories.append(c)

    price_max = profile.get("price_max")

    # Stage 1: category fetch (O(1) per category, very fast)
    if categories:
        with timed("chat.category_fetch_ms") as t:
            per_page = 80 if price_max else 30
            for cat in categories:
                cat_result = rec.store.get_by_category(cat, page=1, per_page=per_page)
                for p in cat_result.get("products", []):
                    pid = p.get("id")
                    if pid and pid not in seen_ids:
                        seen_ids.add(pid)
                        results.append({"product": p})
        timings["category_fetch_ms"] = t["ms"]

    # Stage 2: full-text search ONLY if category lookup yielded too few results
    # OR if confidence was medium/low (query might have nuanced terms beyond cat)
    confidence = profile.get("_confidence", 0)
    need_text_search = (
        len(results) < 10
        or confidence < 0.5
        or not categories
    )

    if need_text_search:
        with timed("chat.text_search_ms") as t:
            raw = rec.search(message, page=1, per_page=25)
        timings["text_search_ms"] = t["ms"]
        for p in raw.get("products", []):
            pid = p.get("id")
            if pid and pid not in seen_ids:
                seen_ids.add(pid)
                results.append({"product": p})

    # Stage 3: cold-start fallback only if almost nothing was found
    if len(results) < 4:
        with timed("chat.cold_start_ms") as t:
            cs = rec.cold_start(
                age=age,
                sex=profile.get("sex") or "M",
                region=profile.get("region") or "SP",
                k=12,
            )
        timings["cold_start_ms"] = t["ms"]
        for item in cs.get("products", []):
            pid = item.get("product", {}).get("id")
            if pid and pid not in seen_ids:
                seen_ids.add(pid)
                results.append(item)

    # Budget filter — hard cap when user was explicit.
    # Always enforce the budget; better to return fewer results than wrong-priced ones.
    if price_max:
        results = [
            item for item in results
            if (item.get("product", {}).get("effective_price") is not None
                and (item.get("product", {}).get("effective_price") or 0) <= price_max)
        ]

    # Re-rank: priority categories first
    if categories:
        priority = [c.lower() for c in categories]

        def _priority(item: dict) -> int:
            cn = item.get("product", {}).get("category_name", "").lower()
            try:
                return priority.index(cn)
            except ValueError:
                return len(priority)

        results.sort(key=_priority)

    # Negations: filter out excluded terms
    negations = profile.get("_negations") or []
    if negations:
        before = len(results)
        results = [
            item for item in results
            if not any(
                n in normalize_text(item.get("product", {}).get("title", ""))
                for n in negations
            )
        ]
        if before != len(results):
            timings["negations_filtered"] = before - len(results)

    return results[:16], timings


# ═══════════════════════════════════════════════════════════════════
#  Main endpoint
# ═══════════════════════════════════════════════════════════════════


@bp.post("/api/chat")
def chat():
    """
    Cascade pipeline:
    cache -> local router -> search -> local format (or LLM if flagged)
    """
    rid = new_request_id()
    set_request_id(rid)

    data = request.get_json(force=True) or {}
    message = (data.get("message") or "").strip()
    history = data.get("history") or []
    use_format = data.get("format", True)

    if not message:
        return jsonify({"error": "message is required", "request_id": rid}), 400
    if len(message) > CHAT_MESSAGE_MAX_LENGTH:
        return jsonify({
            "error": f"message too long (max {CHAT_MESSAGE_MAX_LENGTH} chars)",
            "request_id": rid,
        }), 400

    log_info("chat_start", len=len(message), msg_preview=message[:60])

    try:
        rec = _get_rec()
        timings: dict[str, float] = {}
        t_total = time.perf_counter()

        # ── STEP 1: Response cache ────────────────────────────────
        cache_key = normalize_text(message)
        cached = _response_cache_get(cache_key)
        if cached:
            log_info("chat_cache_hit")
            metrics.incr("chat.cache_hits")
            record_route_decision(
                "cache_hit", endpoint="chat", confidence=1.0, used_llm=False
            )
            cached_copy = dict(cached)
            cached_copy["request_id"] = rid
            cached_copy["cached"] = True
            return jsonify(cached_copy)

        metrics.incr("chat.cache_misses")

        # ── STEP 2: Local intent extraction via router ────────────
        with timed("chat.route_ms") as t:
            verdict = route(
                message,
                llm_enabled=USE_LLM and USE_LLM_CHAT_EXTRACT and bool(OPENAI_API_KEY),
                high_threshold=LOCAL_HIGH_CONFIDENCE,
                med_threshold=LOCAL_MED_CONFIDENCE,
            )
        timings["route_ms"] = t["ms"]

        log_info(
            "chat_routed",
            decision=verdict.decision.value,
            confidence=verdict.confidence,
            reason=verdict.reason,
        )
        record_route_decision(
            verdict.decision.value,
            endpoint="chat",
            confidence=verdict.confidence,
            used_llm=verdict.should_call_llm,
        )

        # ── STEP 3: Build profile (possibly with LLM) ─────────────
        profile = intent_to_profile(verdict.intent)
        extraction_source = "local"

        if verdict.should_call_llm:
            try:
                with timed("chat.llm_extract_ms") as t:
                    llm_data, _ = extract_profile_llm(message)
                timings["llm_extract_ms"] = t["ms"]
                profile = merge_llm_profile(verdict.intent, llm_data)
                profile["_confidence"] = verdict.confidence
                extraction_source = "local+llm"
                log_info("chat_llm_extract_ok", ms=timings["llm_extract_ms"])
            except LLMUnavailable as e:
                log_warn("chat_llm_extract_failed", err=str(e)[:80])
                # Graceful fallback — keep local profile
                extraction_source = "local (llm fallback failed)"
                metrics.incr("chat.llm_extract_fallback")

        profile["_source"] = extraction_source

        # ── STEP 4: Catalog search ────────────────────────────────
        products, search_timings = _search_with_profile(message, profile, rec)
        timings.update(search_timings)

        # ── STEP 5: Response formatting ───────────────────────────
        if not products:
            reply = format_empty()
            format_source = "empty_template"
        elif use_format and USE_LLM and USE_LLM_CHAT_FORMAT and bool(OPENAI_API_KEY):
            try:
                with timed("chat.llm_format_ms") as t:
                    reply, _ = format_response_llm(message, products, profile, history)
                timings["llm_format_ms"] = t["ms"]
                format_source = "llm"
            except LLMUnavailable as e:
                log_warn("chat_llm_format_failed", err=str(e)[:80])
                reply = format_response_local(message, products, profile)
                format_source = "template (llm fallback failed)"
                metrics.incr("chat.llm_format_fallback")
        else:
            with timed("chat.template_format_ms") as t:
                reply = format_response_local(message, products, profile)
            timings["template_format_ms"] = t["ms"]
            format_source = "template"

        timings["total_ms"] = elapsed_ms(t_total)

        response_payload = {
            "request_id": rid,
            "reply": reply,
            "products": products,
            "profile_extracted": profile,
            "router": verdict.to_dict(),
            "extraction_source": extraction_source,
            "format_source": format_source,
            "timings": timings,
            "cached": False,
        }

        # ── STEP 6: Cache the response ────────────────────────────
        _response_cache_put(cache_key, response_payload)

        log_info(
            "chat_done",
            total_ms=timings["total_ms"],
            products=len(products),
            extraction=extraction_source,
            format=format_source,
            decision=verdict.decision.value,
        )

        return jsonify(response_payload)

    except Exception as e:
        log.exception("chat error (rid=%s)", rid)
        return jsonify({
            "error": "Internal server error",
            "request_id": rid,
        }), 500


# ═══════════════════════════════════════════════════════════════════
#  Health check
# ═══════════════════════════════════════════════════════════════════


@bp.get("/api/health/chat")
def health():
    has_key = bool(OPENAI_API_KEY)
    return jsonify({
        "service": "chat",
        "status": "ok" if (not USE_LLM_CHAT_EXTRACT or has_key) else "degraded",
        "openai_key_set": has_key,
        "num_products": get_store().total,
        "feature_flags": {
            "use_llm": USE_LLM,
            "use_llm_chat_extract": USE_LLM_CHAT_EXTRACT,
            "use_llm_chat_format": USE_LLM_CHAT_FORMAT,
            "local_high_confidence": LOCAL_HIGH_CONFIDENCE,
            "local_med_confidence": LOCAL_MED_CONFIDENCE,
        },
        "extract_cache_stats": llm_cache_stats(),
        "circuit_breaker": circuit_state(),
    })


# ═══════════════════════════════════════════════════════════════════
#  Standalone
# ═══════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import os
    from config import setup_logging
    setup_logging()
    app = Flask(__name__)
    app.register_blueprint(bp)
    port = int(os.getenv("CHAT_PORT", "5020"))
    log.info("Chat API: http://127.0.0.1:%d", port)
    app.run(host="127.0.0.1", port=port, debug=False)
