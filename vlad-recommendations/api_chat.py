"""
API 2 — Chatbot Conversacional com IA
GPT extrai intenção do texto → busca produtos → GPT formata resposta.

Endpoints:
    POST /api/chat
    GET  /api/health/chat

Standalone:
    python api_chat.py                → http://127.0.0.1:5020

Requer:
    OPENAI_API_KEY no .env
"""

import os
import time
from flask import Blueprint, Flask, request, jsonify
from dotenv import load_dotenv

load_dotenv()

from data_store import get_store
from recommender import Recommender
from chat import extract_profile, format_response

# ─── Blueprint ────────────────────────────────────────────────────
bp = Blueprint("chat", __name__)


def _get_rec() -> Recommender:
    if not hasattr(bp, "_rec"):
        bp._rec = Recommender(get_store())
    return bp._rec


# ─── POST /api/chat ──────────────────────────────────────────────
@bp.post("/api/chat")
def chat():
    """
    Recebe mensagem em linguagem natural e retorna recomendações
    com resposta conversacional gerada por IA.

    Body JSON:
        {
            "message": "Quero um presente pra minha filha de 8 anos até R$100",
            "format":  true    # se true, GPT formata a resposta (opcional, padrão true)
        }

    Response:
        {
            "reply":             "Markdown com recomendação do Vlad Expert",
            "products":          [ { "product": {...} }, ... ],
            "profile_extracted": { "age", "sex", "region", "query", "price_max" },
            "timings":           { "gpt_extract_ms", "cold_start_ms", "search_ms",
                                   "gpt_format_ms", "total_ms" }
        }

    Pipeline:
        1. GPT extrai perfil (idade, sexo, região, query) da mensagem
        2. Cold-start busca produtos por perfil demográfico
        3. Se GPT extraiu query, busca textual complementar
        4. Merge + deduplicação dos resultados
        5. GPT formata resposta consultiva (se format=true)
    """
    data       = request.get_json(force=True) or {}
    message    = (data.get("message") or "").strip()
    use_format = data.get("format", True)
    history    = data.get("history", [])   # lista de {role, content} da conversa

    if not message:
        return jsonify({"error": "message is required"}), 400

    rec = _get_rec()

    try:
        timings = {}

        # Step 1: GPT extrai intenção
        profile, extract_ms = extract_profile(message)
        timings["gpt_extract_ms"] = extract_ms

        age       = int(profile.get("age", 25))
        sex       = profile.get("sex", "M")
        region    = profile.get("region", "SP")
        query     = profile.get("query", "")
        category  = (profile.get("category") or "").strip()
        price_max = profile.get("price_max")
        try:
            price_max = float(price_max) if price_max else None
        except (ValueError, TypeError):
            price_max = None

        # Age-based category inference: always use child categories when age <= 12
        # Brinquedos is the default gift category for children
        # Only keep Infantil/clothing if message explicitly asks for shoes/clothes
        child_categories = []
        if age <= 12:
            child_categories = ["Brinquedos", "Infantil", "Bebê"]
            _shoe_kw = {"tenis", "sapato", "sandalia", "bota", "chinelo",
                        "calcado", "calcados", "roupa", "camiseta", "vestido",
                        "short", "calca", "meia", "uniforme"}
            import unicodedata as _ud, re as _re2
            def _bare(t):
                n = _ud.normalize("NFKD", t.lower())
                return "".join(c for c in n if not _ud.combining(c))
            _msg_bare = _bare(message)
            _has_shoe = any(w in _msg_bare for w in _shoe_kw)
            # Force Brinquedos unless user explicitly asked for clothing/shoes
            if not _has_shoe:
                category = "Brinquedos"

        # Step 2: ALWAYS search with the raw user message first (most reliable)
        t0 = time.perf_counter()
        raw_result = rec.search(message, page=1, per_page=30)
        timings["raw_search_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        raw_products = [{"product": p} for p in raw_result["products"]]

        # Step 2b: Also search with GPT-extracted query (if different from message)
        gpt_products = []
        if query and query.strip().lower() != message.strip().lower():
            t0 = time.perf_counter()
            search_result = rec.search(query, page=1, per_page=30)
            timings["search_ms"] = round((time.perf_counter() - t0) * 1000, 2)
            gpt_products = [{"product": p} for p in search_result["products"]]

        # Merge: raw message results have priority, GPT results fill gaps
        search_products = list(raw_products)
        seen_ids = {item.get("product", {}).get("id") for item in search_products}
        for item in gpt_products:
            pid = item.get("product", {}).get("id")
            if pid and pid not in seen_ids:
                search_products.append(item)
                seen_ids.add(pid)

        # Step 2c: Fetch directly from target categories to guarantee relevant products
        # For child queries: always fetch Infantil/Brinquedos/Bebê
        # For other queries with identified category: fetch from that category
        # When price_max is set, fetch more products so cheap ones aren't missed
        cat_per_page = 120 if price_max else 30
        fetch_cats = child_categories if child_categories else ([category] if category else [])
        for fetch_cat in fetch_cats:
            cat_result = rec.store.get_by_category(fetch_cat, page=1, per_page=cat_per_page)
            for p in cat_result["products"]:
                pid = p.get("id")
                if pid and pid not in seen_ids:
                    search_products.append({"product": p})
                    seen_ids.add(pid)

        # Step 3: Cold-start como ÚLTIMO FALLBACK (só se quase nada foi encontrado)
        cold_products = []
        if len(search_products) < 4:
            t0         = time.perf_counter()
            rec_result = rec.cold_start(age, sex, region, k=12)
            timings["cold_start_ms"] = round((time.perf_counter() - t0) * 1000, 2)
            cold_products = rec_result["products"]

        # Step 4: Merge — busca textual tem prioridade total
        all_products = search_products + cold_products
        seen, unique = set(), []
        for item in all_products:
            pid = item.get("product", {}).get("id")
            if pid and pid not in seen:
                seen.add(pid)
                unique.append(item)

        # Step 4b: Apply price_max filter (keep within budget, but keep at least 4)
        if price_max:
            in_budget  = [item for item in unique
                          if (item.get("product", {}).get("effective_price") or 0) <= price_max
                          and item.get("product", {}).get("effective_price") is not None]
            if len(in_budget) >= 4:
                unique = in_budget

        # Step 4c: Re-rank by category intent (ordered — first category gets best spots)
        if category or child_categories:
            # Build ordered priority list (no duplicates, order matters)
            seen_pc: set = set()
            priority_cats: list[str] = []
            for c in ([category] + child_categories):
                cl = c.lower()
                if cl and cl not in seen_pc:
                    priority_cats.append(cl)
                    seen_pc.add(cl)

            # Sort in_cat by priority order so top category appears first
            def _cat_priority(item: dict) -> int:
                cn = item.get("product", {}).get("category_name", "").lower()
                try:
                    return priority_cats.index(cn)
                except ValueError:
                    return len(priority_cats)

            in_cat  = [item for item in unique if _cat_priority(item) < len(priority_cats)]
            out_cat = [item for item in unique if _cat_priority(item) == len(priority_cats)]
            in_cat.sort(key=_cat_priority)
            unique = in_cat + out_cat

        unique = unique[:16]

        # Step 5: GPT formata resposta (com histórico conversacional se disponível)
        reply = ""
        if use_format:
            reply, fmt_ms = format_response(message, unique, profile, history=history)
            timings["gpt_format_ms"] = fmt_ms

        timings["total_ms"] = round(sum(timings.values()), 2)

        return jsonify({
            "reply":             reply,
            "products":          unique,
            "profile_extracted": profile,
            "timings":           timings,
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# ─── GET /api/health/chat ────────────────────────────────────────
@bp.get("/api/health/chat")
def health():
    has_key = bool(os.getenv("OPENAI_API_KEY"))
    return jsonify({
        "service":        "chat",
        "status":         "ok" if has_key else "warning",
        "openai_key_set": has_key,
        "num_products":   get_store().total,
    })


# ═══ Standalone Mode ══════════════════════════════════════════════
if __name__ == "__main__":
    app = Flask(__name__)
    app.register_blueprint(bp)
    port = int(os.getenv("CHAT_PORT", "5020"))
    print(f"[Chat API] http://127.0.0.1:{port}")
    app.run(host="127.0.0.1", port=port, debug=False)
