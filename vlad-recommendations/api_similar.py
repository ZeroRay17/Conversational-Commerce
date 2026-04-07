"""
API 3 — Recomendação de Itens Similares
Ao clicar num produto, retorna produtos similares por sub-categoria,
marca, palavras-chave do título e faixa de preço.

Endpoints:
    GET  /api/recommend/similar/<item_id>
    GET  /api/product/<item_id>
    GET  /api/products
    GET  /api/health/similar

Standalone:
    python api_similar.py             → http://127.0.0.1:5030
"""

import os
from flask import Blueprint, Flask, request, jsonify
from dotenv import load_dotenv

load_dotenv()

from data_store import get_store
from recommender import Recommender

# ─── Blueprint ────────────────────────────────────────────────────
bp = Blueprint("similar", __name__)


def _get_rec() -> Recommender:
    if not hasattr(bp, "_rec"):
        bp._rec = Recommender(get_store())
    return bp._rec


# ─── GET /api/recommend/similar/<item_id> ─────────────────────────
@bp.get("/api/recommend/similar/<item_id>")
def similar(item_id):
    """
    Retorna produtos similares ao item clicado.

    Algoritmo multi-sinal:
        +5  mesma sub-categoria
        +3  mesma marca
        +2  mesma categoria
        +1  mesmo departamento
        +1  por palavra-chave compartilhada no título (max 5)
        +0..1  bônus por faixa de preço similar

    Query params:
        k   (int, optional) — quantidade de resultados (padrão 8, max 20)

    Response:
        {
            "strategy": "similar_items",
            "source":   { produto clicado },
            "products": [ { "product": {...} }, ... ],
            "found":    8,
            "timings":  { "search_ms", "total_ms" }
        }
    """
    k = min(max(1, int(request.args.get("k", 8))), 20)

    try:
        result = _get_rec().similar_items(item_id, k=k)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ─── GET /api/product/<item_id> ───────────────────────────────────
@bp.get("/api/product/<item_id>")
def product_detail(item_id):
    """
    Retorna detalhes de um produto específico.

    Response:
        {
            "product": {
                "id", "title", "imgUrl", "effective_price",
                "original_price", "stars", "reviews",
                "category_name", "department", "sub_category",
                "brand", "slug", "productURL", "is_available"
            },
            "timings": { "fetch_ms" }
        }
    """
    try:
        result = _get_rec().get_product(item_id)
        return jsonify(result)
    except KeyError as e:
        return jsonify({"error": str(e)}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ─── GET /api/products ────────────────────────────────────────────
@bp.get("/api/products")
def search_products():
    """
    Busca textual de produtos (substring match).

    Query params:
        q        (str, optional) — termo de busca
        page     (int, optional) — página (padrão 1)
        per_page (int, optional) — itens por página (padrão 24, max 60)

    Response:
        {
            "products": [ {...}, ... ],
            "found":    274,
            "page":     1,
            "per_page": 24,
            "timings":  { "search_ms" }
        }
    """
    q        = request.args.get("q", "")
    page     = max(1, int(request.args.get("page", 1)))
    per_page = min(max(1, int(request.args.get("per_page", 24))), 60)

    try:
        return jsonify(_get_rec().search(q, page, per_page))
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ─── GET /api/categories ──────────────────────────────────────────
@bp.get("/api/categories")
def list_categories():
    """Top categories with product counts."""
    top_n = min(max(1, int(request.args.get("top", 20))), 50)
    return jsonify(get_store().categories_with_counts(top_n))


# ─── GET /api/products/category/<name> ────────────────────────────
@bp.get("/api/products/category/<path:category>")
def products_by_category(category):
    """All products of an exact category, paginated."""
    page     = max(1, int(request.args.get("page", 1)))
    per_page = min(max(1, int(request.args.get("per_page", 60))), 120)
    return jsonify(get_store().get_by_category(category, page, per_page))


# ─── GET /api/health/similar ─────────────────────────────────────
@bp.get("/api/health/similar")
def health():
    store = get_store()
    return jsonify({
        "service":       "similar",
        "status":        "ok",
        "num_products":  store.total,
        "num_categories": len(store.categories),
    })


# ═══ Standalone Mode ══════════════════════════════════════════════
if __name__ == "__main__":
    app = Flask(__name__)
    app.register_blueprint(bp)
    port = int(os.getenv("SIMILAR_PORT", "5030"))
    print(f"[Similar API] http://127.0.0.1:{port}")
    app.run(host="127.0.0.1", port=port, debug=False)
