"""
API 1 — Cold-Start Recommendations
Recomendações baseadas em perfil demográfico (idade, sexo, região).
Não requer histórico de compras ou cliques.

Endpoints:
    POST /api/recommend/cold-start
    GET  /api/health/cold-start

Standalone:
    python api_cold_start.py          → http://127.0.0.1:5010
"""

import os
import time
from flask import Blueprint, Flask, request, jsonify
from dotenv import load_dotenv

load_dotenv()

from data_store import get_store
from recommender import Recommender

# ─── Blueprint ────────────────────────────────────────────────────
bp = Blueprint("cold_start", __name__)


def _get_rec() -> Recommender:
    """Lazy-init recommender (works both as blueprint and standalone)."""
    if not hasattr(bp, "_rec"):
        bp._rec = Recommender(get_store())
    return bp._rec


# ─── POST /api/recommend/cold-start ──────────────────────────────
@bp.post("/api/recommend/cold-start")
def cold_start():
    """
    Recebe perfil demográfico e retorna recomendações personalizadas.

    Body JSON:
        {
            "age":    25,          # idade (int, obrigatório)
            "sex":    "M",         # sexo: "M" ou "F" (obrigatório)
            "region": "SP",        # UF (obrigatório)
            "k":      20           # quantidade de produtos (opcional, padrão 20, max 40)
        }

    Response:
        {
            "strategy": "cold_start",
            "profile":  { "age", "sex", "region", "top_categories", "price_range" },
            "products": [ { "product": {...} }, ... ],
            "found":    20,
            "timings":  { "profile_build_ms", "search_ms", "total_ms" }
        }
    """
    data   = request.get_json(force=True) or {}
    age    = data.get("age")
    sex    = data.get("sex")
    region = data.get("region")

    if age is None or sex is None or region is None:
        return jsonify({"error": "age, sex, and region are required"}), 400

    k = min(max(1, int(data.get("k", 20))), 40)

    try:
        result = _get_rec().cold_start(int(age), sex, region, k=k)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ─── GET /api/health/cold-start ──────────────────────────────────
@bp.get("/api/health/cold-start")
def health():
    store = get_store()
    return jsonify({
        "service":       "cold-start",
        "status":        "ok",
        "num_products":  store.total,
        "num_categories": len(store.categories),
    })


# ═══ Standalone Mode ══════════════════════════════════════════════
if __name__ == "__main__":
    app = Flask(__name__)
    app.register_blueprint(bp)
    port = int(os.getenv("COLD_START_PORT", "5010"))
    print(f"[Cold-Start API] http://127.0.0.1:{port}")
    app.run(host="127.0.0.1", port=port, debug=False)
