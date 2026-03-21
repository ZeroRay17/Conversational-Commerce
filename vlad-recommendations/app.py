"""
Vlad Recommendations API
Unified recommendation system: demographics cold-start + vector similarity.
"""

import os
import time
from flask import Flask, request, jsonify, render_template
from dotenv import load_dotenv
import typesense

load_dotenv()

from recommender import Recommender  # noqa: E402
from chat import extract_profile, format_response  # noqa: E402

# ─── Flask Setup ─────────────────────────────────────────────────────
app = Flask(__name__)

# ─── Typesense Client ────────────────────────────────────────────────
client = typesense.Client({
    "nodes": [{
        "host": os.getenv("TYPESENSE_HOST", "localhost"),
        "port": int(os.getenv("TYPESENSE_PORT", "8108")),
        "protocol": os.getenv("TYPESENSE_PROTOCOL", "http"),
    }],
    "api_key": os.getenv("TYPESENSE_API_KEY", "xyz"),
    "connection_timeout_seconds": 5,
})

COLLECTION = os.getenv("TYPESENSE_COLLECTION", "amazon_products")
rec = Recommender(client, COLLECTION)


# ─── Timing Middleware ───────────────────────────────────────────────
@app.after_request
def add_timing_header(response):
    """Add X-Request-Time-Ms header to every response."""
    if hasattr(request, "_start_time"):
        elapsed = round((time.perf_counter() - request._start_time) * 1000, 2)
        response.headers["X-Request-Time-Ms"] = str(elapsed)
    return response


@app.before_request
def start_timer():
    request._start_time = time.perf_counter()


# ═══════════════════════════════════════════════════════════════════
#  ROUTES
# ═══════════════════════════════════════════════════════════════════

@app.get("/")
def index():
    return render_template("index.html")


# ─── 1. Cold-Start Recommendations (Demographics) ───────────────────
@app.post("/api/recommend/cold-start")
def api_cold_start():
    """
    Body: { "age": 25, "sex": "M", "region": "SP", "k": 12 }
    Returns personalized recommendations for a new user.
    """
    data = request.get_json(force=True) or {}

    age = data.get("age")
    sex = data.get("sex")
    region = data.get("region")

    if age is None or sex is None or region is None:
        return jsonify({"error": "age, sex, and region are required"}), 400

    k = min(max(1, int(data.get("k", 12))), 30)

    try:
        result = rec.cold_start(int(age), sex, region, k=k)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ─── 2. Similar Items (Item Click → Vector Search) ──────────────────
@app.get("/api/recommend/similar/<item_id>")
def api_similar(item_id):
    """
    Returns products similar to the clicked item via vector nearest-neighbor.
    Query: ?k=12
    """
    k = min(max(1, int(request.args.get("k", 12))), 30)

    try:
        result = rec.similar_items(item_id, k=k)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ─── 3. Product Search ──────────────────────────────────────────────
@app.get("/api/products")
def api_products():
    """
    Query: ?q=laptop&page=1&per_page=24
    """
    q = request.args.get("q", "*")
    page = max(1, int(request.args.get("page", 1)))
    per_page = min(max(1, int(request.args.get("per_page", 24))), 60)

    try:
        result = rec.search(q, page, per_page)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ─── 4. Product Detail ──────────────────────────────────────────────
@app.get("/api/product/<item_id>")
def api_product(item_id):
    try:
        result = rec.get_product(item_id)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 404


# ─── 5. Chat (GPT-powered conversational recommendations) ───────────
@app.post("/api/chat")
def api_chat():
    """
    Body: { "message": "quero um presente pra minha filha de 8 anos" }
    Uses GPT to extract intent, then recommends via Typesense, then formats.
    """
    data = request.get_json(force=True) or {}
    message = (data.get("message") or "").strip()
    use_format = data.get("format", True)

    if not message:
        return jsonify({"error": "message is required"}), 400

    try:
        timings = {}

        # Step 1: GPT extracts profile from natural language
        profile, extract_ms = extract_profile(message)
        timings["gpt_extract_ms"] = extract_ms

        age = int(profile.get("age", 25))
        sex = profile.get("sex", "M")
        region = profile.get("region", "SP")
        query = profile.get("query", "")

        # Step 2: Get recommendations (cold-start + optional search)
        import time
        t0 = time.perf_counter()
        rec_result = rec.cold_start(age, sex, region, k=12)
        timings["typesense_cold_start_ms"] = round(
            (time.perf_counter() - t0) * 1000, 2
        )

        # If GPT extracted a specific query, also do a text search
        search_products = []
        if query:
            t0 = time.perf_counter()
            search_result = rec.search(query, page=1, per_page=8)
            timings["typesense_search_ms"] = round(
                (time.perf_counter() - t0) * 1000, 2
            )
            search_products = [
                {"product": p} for p in search_result["products"]
            ]

        # Merge: prioritize search results, fill with cold-start
        all_products = search_products + rec_result["products"]
        # Deduplicate by id
        seen = set()
        unique_products = []
        for p in all_products:
            pid = p.get("product", {}).get("id")
            if pid and pid not in seen:
                seen.add(pid)
                unique_products.append(p)
        unique_products = unique_products[:12]

        # Step 3: GPT formats the response (only if enabled)
        reply = ""
        if use_format:
            reply, format_ms = format_response(message, unique_products, profile)
            timings["gpt_format_ms"] = format_ms

        timings["total_ms"] = round(
            extract_ms
            + timings.get("typesense_cold_start_ms", 0)
            + timings.get("typesense_search_ms", 0)
            + timings.get("gpt_format_ms", 0),
            2,
        )

        return jsonify({
            "reply": reply,
            "products": unique_products,
            "profile_extracted": profile,
            "timings": timings,
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# ─── 6. Health Check ────────────────────────────────────────────────
@app.get("/api/health")
def health():
    try:
        info = client.collections[COLLECTION].retrieve()
        return jsonify({
            "status": "ok",
            "collection": COLLECTION,
            "num_documents": info.get("num_documents"),
        })
    except Exception as e:
        return jsonify({"status": "error", "detail": str(e)}), 500


# ═══════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    port = int(os.getenv("FLASK_PORT", "5001"))
    app.run(host="127.0.0.1", port=port, debug=True)
