"""
Vlad Recommendations — Gateway
Registra as 3 APIs como Blueprints + serve o frontend.

APIs:
    1. POST /api/recommend/cold-start   → api_cold_start.py
    2. POST /api/chat                   → api_chat.py
    3. GET  /api/recommend/similar/<id> → api_similar.py
       GET  /api/products               → api_similar.py
       GET  /api/product/<id>           → api_similar.py

Health:
    GET  /api/health                    → status geral
    GET  /api/health/cold-start
    GET  /api/health/chat
    GET  /api/health/similar

Uso:
    python app.py                       → http://127.0.0.1:5001
"""

import os
import time
from flask import Flask, request, jsonify, render_template
from dotenv import load_dotenv

load_dotenv()

from data_store import get_store       # noqa: E402
from api_cold_start import bp as bp_cold_start   # noqa: E402
from api_chat import bp as bp_chat               # noqa: E402
from api_similar import bp as bp_similar         # noqa: E402
from api_gift import bp as bp_gift               # noqa: E402

# ─── Flask Setup ──────────────────────────────────────────────────
app = Flask(__name__)

# ─── Register Blueprints ─────────────────────────────────────────
app.register_blueprint(bp_cold_start)
app.register_blueprint(bp_chat)
app.register_blueprint(bp_similar)
app.register_blueprint(bp_gift)


# ─── Timing Middleware ────────────────────────────────────────────
@app.before_request
def start_timer():
    request._start_time = time.perf_counter()


@app.after_request
def add_timing_header(response):
    if hasattr(request, "_start_time"):
        elapsed = round((time.perf_counter() - request._start_time) * 1000, 2)
        response.headers["X-Request-Time-Ms"] = str(elapsed)
    return response


# ─── Frontend ─────────────────────────────────────────────────────
@app.get("/")
def index():
    return render_template("index.html")


# ─── Global Health ────────────────────────────────────────────────
@app.get("/api/health")
def health():
    store = get_store()
    return jsonify({
        "status":        "ok",
        "num_documents": store.total,
        "categories":    len(store.categories),
        "services": {
            "cold_start": "/api/health/cold-start",
            "chat":       "/api/health/chat",
            "similar":    "/api/health/similar",
        },
    })


# ═══════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    port = int(os.getenv("FLASK_PORT", "5001"))
    print(f"\n{'='*60}")
    print(f"  Vlad Recommendations Gateway")
    print(f"  http://127.0.0.1:{port}")
    print(f"{'='*60}")
    print(f"  API 1 — Cold-Start:  POST /api/recommend/cold-start")
    print(f"  API 2 — Chat IA:     POST /api/chat")
    print(f"  API 3 — Similares:   GET  /api/recommend/similar/<id>")
    print(f"  API 4 — Presente:    POST /api/recommend/gift")
    print(f"  Busca:               GET  /api/products?q=...")
    print(f"  Categorias:          GET  /api/categories")
    print(f"  Por categoria:       GET  /api/products/category/<name>")
    print(f"  Health:              GET  /api/health")
    print(f"{'='*60}\n")
    app.run(host="127.0.0.1", port=port, debug=False)
