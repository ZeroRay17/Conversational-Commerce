import os
from flask import Flask, render_template, request, jsonify, abort
from dotenv import load_dotenv
import typesense

load_dotenv()

app = Flask(__name__)

# --- CONFIG TYPESENSE ---
TYPESENSE_HOST = os.getenv("TYPESENSE_HOST", "localhost")
TYPESENSE_PORT = int(os.getenv("TYPESENSE_PORT", "8108"))
TYPESENSE_PROTOCOL = os.getenv("TYPESENSE_PROTOCOL", "http")
TYPESENSE_API_KEY = os.getenv("TYPESENSE_API_KEY", "xyz")
COLLECTION_NAME = os.getenv("TYPESENSE_COLLECTION", "amazon_products")

client = typesense.Client({
    "nodes": [{"host": TYPESENSE_HOST, "port": TYPESENSE_PORT, "protocol": TYPESENSE_PROTOCOL}],
    "api_key": TYPESENSE_API_KEY,
    "connection_timeout_seconds": 10
})

# --- Helpers ---
def search_products(q: str, page: int, per_page: int):
    q = q or "*"
    search_params = {
    "q": q,
    "query_by": "title,category_name",
    "page": page,
    "per_page": per_page,
    "prefix": "true,true"
}

    # When browsing everything, show "popular" first (works better than relevance for q="*")
    if q == "*" or q.strip() == "":
        search_params["sort_by"] = "boughtInLastMonth:desc,stars:desc,reviews:desc"

    return client.collections[COLLECTION_NAME].documents.search(search_params)

def get_doc(doc_id: str):
    return client.collections[COLLECTION_NAME].documents[doc_id].retrieve()

def recommendations_for(doc_id: str, k: int = 12):
    p = get_doc(doc_id)

    price = float(p.get("price") or 0)
    category_id = p.get("category_id")

    # faixa de preço (±20%)
    low = max(0.0, price * 0.50)
    high = price * 1.50 if price > 0 else 999999.0

    # ✅ EXCLUI o próprio item via filter_by (não via exclude_ids)
    filter_by_parts = []
    if category_id is not None:
        filter_by_parts.append(f"category_id:={int(category_id)}")
    filter_by_parts.append(f"price:[{low}..{high}]")
    filter_by_parts.append(f"id:!={doc_id}")  # ✅ aqui exclui o doc atual
    filter_by = " && ".join(filter_by_parts)

    title = (p.get("title") or "").strip()
    q1 = title if title else "*"

    # 1) tenta similaridade por título + filtros
    res = client.collections[COLLECTION_NAME].documents.search({
        "q": q1,
        "query_by": "title",
        "filter_by": filter_by,
        "per_page": k,
        "prefix": "true",  # ✅ evita precisar de infix
        "sort_by": "boughtInLastMonth:desc,stars:desc,reviews:desc"
    })

    # 2) fallback: amplia faixa de preço e usa q="*"
    if len(res.get("hits", [])) < max(3, k // 4):
        low2 = max(0.0, price * 0.60)
        high2 = price * 1.40 if price > 0 else 999999.0

        filter_by2_parts = []
        if category_id is not None:
            filter_by2_parts.append(f"category_id:={int(category_id)}")
        filter_by2_parts.append(f"price:[{low2}..{high2}]")
        filter_by2_parts.append(f"id:!={doc_id}")
        filter_by2 = " && ".join(filter_by2_parts)

        res = client.collections[COLLECTION_NAME].documents.search({
            "q": "*",
            "filter_by": filter_by2,
            "per_page": k,
            "sort_by": "boughtInLastMonth:desc,stars:desc,reviews:desc"
        })

    return p, res

# --- ROUTES ---
@app.route("/")
def index():
    q = request.args.get("q", "")
    return render_template("index.html", q=q)

@app.route("/api/products")
def api_products():
    q = request.args.get("q", "*")
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 24))

    # guardrails
    page = max(1, page)
    per_page = min(max(1, per_page), 60)

    try:
        res = search_products(q, page, per_page)
        return jsonify(res)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/product/<doc_id>")
def api_product(doc_id):
    try:
        doc = get_doc(doc_id)
        return jsonify(doc)
    except Exception as e:
        return jsonify({"error": str(e)}), 404

@app.route("/api/recommendations/<doc_id>")
def api_recommendations(doc_id):
    k = int(request.args.get("k", 12))
    k = min(max(1, k), 24)
    try:
        _, recs = recommendations_for(doc_id, k=k)
        return jsonify(recs)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/product/<doc_id>")
def product_page(doc_id):
    try:
        p, recs = recommendations_for(doc_id, k=12)
        return render_template("detail.html", p=p, recommendations=recs.get("hits", []))
    except Exception as e:
        abort(404, str(e))

if __name__ == "__main__":
    port = int(os.getenv("FLASK_PORT", "5000"))
    app.run(debug=True, port=port)
