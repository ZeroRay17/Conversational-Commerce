"""
Vlad Recommendations — API Gateway

Registers all blueprints and exposes observability endpoints.

APIs:
    POST /api/recommend/cold-start      → api_cold_start.py
    POST /api/chat                      → api_chat.py (cascade pipeline)
    GET  /api/recommend/similar/<id>    → api_similar.py
    POST /api/recommend/gift            → api_gift.py
    GET  /api/products                  → api_similar.py
    GET  /api/product/<id>              → api_similar.py
    GET  /api/categories                → api_similar.py
    GET  /api/products/category/<name>  → api_similar.py

Observability:
    GET  /api/health                    → aggregated health + feature flags
    GET  /api/metrics                   → all counters + histograms
    GET  /api/metrics/llm               → LLM usage details
"""

from __future__ import annotations

import logging
import os
import time

from flask import Flask, request, jsonify, render_template
from dotenv import load_dotenv

load_dotenv()

# Import config first — it triggers env loading and logging setup
from config import (  # noqa: E402
    FLASK_PORT, FLASK_HOST, DEBUG,
    OPENAI_API_KEY, setup_logging, feature_flags,
)
setup_logging()
log = logging.getLogger(__name__)

from data_store import get_store                        # noqa: E402
from api_cold_start import bp as bp_cold_start           # noqa: E402
from api_chat import bp as bp_chat                       # noqa: E402
from api_similar import bp as bp_similar                 # noqa: E402
from api_gift import bp as bp_gift                       # noqa: E402
from telemetry import (                                  # noqa: E402
    metrics, recent_llm_calls, new_request_id, set_request_id,
)
from chat import circuit_state, cache_stats as extract_cache_stats  # noqa: E402

# ═══════════════════════════════════════════════════════════════════
#  Flask Setup
# ═══════════════════════════════════════════════════════════════════

app = Flask(__name__)

try:
    from flask_cors import CORS
    CORS(app, resources={r"/api/*": {"origins": "*"}})
except ImportError:
    log.warning("flask-cors not installed, CORS disabled")

# ── Register Blueprints ─────────────────────────────────────────────

app.register_blueprint(bp_cold_start)
app.register_blueprint(bp_chat)
app.register_blueprint(bp_similar)
app.register_blueprint(bp_gift)


# ═══════════════════════════════════════════════════════════════════
#  Middleware — timing + request ID + metrics
# ═══════════════════════════════════════════════════════════════════


@app.before_request
def _start_timer():
    request._start_time = time.perf_counter()
    rid = new_request_id()
    request._rid = rid
    set_request_id(rid)


@app.after_request
def _after(response):
    if hasattr(request, "_start_time"):
        elapsed_ms = round((time.perf_counter() - request._start_time) * 1000, 2)
        response.headers["X-Request-Time-Ms"] = str(elapsed_ms)
        if hasattr(request, "_rid"):
            response.headers["X-Request-Id"] = request._rid
        if request.path.startswith("/api/"):
            metrics.observe(
                "http.request_ms", elapsed_ms,
                path=request.path, status=response.status_code,
            )
    return response


# ═══════════════════════════════════════════════════════════════════
#  Error handlers
# ═══════════════════════════════════════════════════════════════════


@app.errorhandler(404)
def _not_found(e):
    return jsonify({"error": "Not found"}), 404


@app.errorhandler(405)
def _method_not_allowed(e):
    return jsonify({"error": "Method not allowed"}), 405


@app.errorhandler(500)
def _internal_error(e):
    log.exception("Unhandled error: %s", e)
    return jsonify({"error": "Internal server error"}), 500


# ═══════════════════════════════════════════════════════════════════
#  Frontend
# ═══════════════════════════════════════════════════════════════════


@app.get("/")
def index():
    return render_template("index.html")


# ═══════════════════════════════════════════════════════════════════
#  Health + observability endpoints
# ═══════════════════════════════════════════════════════════════════


@app.get("/api/health")
def health():
    store = get_store()
    return jsonify({
        "status": "ok",
        "num_documents": store.total,
        "categories": len(store.categories),
        "openai_key_set": bool(OPENAI_API_KEY),
        "feature_flags": feature_flags(),
        "circuit_breaker": circuit_state(),
        "services": {
            "cold_start": "/api/health/cold-start",
            "chat": "/api/health/chat",
            "similar": "/api/health/similar",
            "gift": "/api/health/gift",
        },
    })


@app.get("/api/metrics")
def api_metrics():
    """Full metrics snapshot — counters, histograms, derived rates."""
    return jsonify(metrics.snapshot())


@app.get("/api/metrics/llm")
def api_metrics_llm():
    """LLM-specific metrics: recent calls, cost estimate, cache stats."""
    snapshot = metrics.snapshot()
    recent = recent_llm_calls(limit=50)
    total_cost = sum(c.get("cost_usd", 0) for c in recent)
    return jsonify({
        "circuit_breaker": circuit_state(),
        "extract_cache": extract_cache_stats(),
        "recent_calls": recent,
        "recent_cost_estimate_usd": round(total_cost, 6),
        "derived": snapshot["derived"],
        "counters": {
            k: v for k, v in snapshot["counters"].items()
            if k.startswith("llm.") or k.startswith("route.") or k.startswith("gift.")
        },
    })


# ═══════════════════════════════════════════════════════════════════
#  Entrypoint
# ═══════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    log.info("=" * 60)
    log.info("  Vlad Recommendations Gateway")
    log.info("  http://%s:%d", FLASK_HOST, FLASK_PORT)
    log.info("=" * 60)
    log.info("  POST /api/recommend/cold-start")
    log.info("  POST /api/chat                  (cascade: local -> LLM)")
    log.info("  GET  /api/recommend/similar/<id>")
    log.info("  POST /api/recommend/gift        (local semantic expansion)")
    log.info("  GET  /api/products?q=...")
    log.info("  GET  /api/categories")
    log.info("  GET  /api/metrics               (counters + histograms)")
    log.info("  GET  /api/metrics/llm           (LLM usage + cost)")
    log.info("  GET  /api/health")
    log.info("=" * 60)
    flags = feature_flags()
    log.info("Feature flags: USE_LLM=%s extract=%s format=%s gift=%s",
             flags["use_llm"], flags["use_llm_chat_extract"],
             flags["use_llm_chat_format"], flags["use_llm_gift"])
    log.info("=" * 60)
    app.run(host=FLASK_HOST, port=FLASK_PORT, debug=DEBUG)
