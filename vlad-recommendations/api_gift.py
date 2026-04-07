"""
API — Gift Recommendation by Habits
Zero OpenAI calls. O(1) habit->category lookup + scored product selection.

Endpoints:
    POST /api/recommend/gift
    GET  /api/health/gift
"""

from __future__ import annotations

import logging
import re
import time
from typing import Any

from flask import Blueprint, request, jsonify

from config import GIFT_HABITS_MAX, GIFT_RESULTS_MAX
from data_store import get_store
from utils import normalize_text, elapsed_ms, HABIT_STOPWORDS

log = logging.getLogger(__name__)

bp = Blueprint("gift", __name__)

# ── Habit -> category mapping (O(1) lookup) ──────────────────────────

_HABIT_CATEGORIES: dict[str, list[str]] = {
    # Cooking
    "cozinhar": ["Cozinha", "Utilidades Domésticas", "Alimentos"],
    "cozinha": ["Cozinha", "Utilidades Domésticas"],
    "gastronomia": ["Cozinha", "Alimentos", "Bebidas"],
    "culinaria": ["Cozinha", "Utilidades Domésticas"],
    "chef": ["Cozinha", "Utilidades Domésticas"],
    "receita": ["Cozinha", "Alimentos"],
    "confeitaria": ["Cozinha", "Alimentos"],
    "bolo": ["Cozinha"],
    "churrasco": ["Cozinha", "Utilidades Domésticas", "Bebidas"],
    "assar": ["Cozinha"],
    "cozinheiro": ["Cozinha", "Utilidades Domésticas"],
    # Sports
    "correr": ["Esportivo", "Calçados"],
    "corrida": ["Esportivo", "Calçados"],
    "academia": ["Esportivo", "Suplementos Alimentares"],
    "musculacao": ["Esportivo", "Suplementos Alimentares"],
    "futebol": ["Esportivo", "Calçados"],
    "yoga": ["Esportivo", "Atividade ao ar livre"],
    "pilates": ["Esportivo"],
    "natacao": ["Esportivo", "Acessórios"],
    "nadar": ["Esportivo"],
    "ciclismo": ["Esportivo", "Atividade ao ar livre"],
    "bicicleta": ["Esportivo", "Atividade ao ar livre"],
    "bike": ["Esportivo", "Atividade ao ar livre"],
    "esporte": ["Esportivo"],
    "caminhada": ["Esportivo", "Calçados"],
    "crossfit": ["Esportivo"],
    "skate": ["Esportivo", "Calçados"],
    "surfe": ["Esportivo"],
    "tenis": ["Esportivo", "Calçados"],
    "basquete": ["Esportivo"],
    "volei": ["Esportivo"],
    "boxe": ["Esportivo"],
    "jiu": ["Esportivo"],
    "muay": ["Esportivo"],
    "lutar": ["Esportivo"],
    "treinar": ["Esportivo", "Suplementos Alimentares"],
    "escalada": ["Esportivo", "Atividade ao ar livre"],
    "trilha": ["Esportivo", "Atividade ao ar livre", "Calçados"],
    "aventura": ["Atividade ao ar livre", "Esportivo"],
    "camping": ["Atividade ao ar livre", "Esportivo"],
    "pesca": ["Atividade ao ar livre"],
    "natureza": ["Atividade ao ar livre"],
    # Games / Tech
    "games": ["Acessórios de Informática", "Brinquedos"],
    "gamer": ["Acessórios de Informática"],
    "videogame": ["Acessórios de Informática", "Brinquedos"],
    "jogar": ["Acessórios de Informática", "Brinquedos"],
    "tabuleiro": ["Brinquedos"],
    "xadrez": ["Brinquedos"],
    "rpg": ["Brinquedos", "Papelaria"],
    "tecnologia": ["Acessórios de Informática", "Celular e Smartphone"],
    "programar": ["Acessórios de Informática"],
    "computador": ["Acessórios de Informática"],
    "celular": ["Celular e Smartphone"],
    "gadget": ["Acessórios de Informática"],
    # Music
    "musica": ["Áudio"],
    "ouvir": ["Áudio"],
    "violao": ["Presente", "Áudio"],
    "guitarra": ["Presente", "Áudio"],
    "piano": ["Presente", "Áudio"],
    "instrumento": ["Presente", "Áudio"],
    "cantar": ["Áudio"],
    # Drinks
    "vinho": ["Bebidas", "Presente"],
    "cerveja": ["Bebidas"],
    "cafe": ["Bebidas", "Alimentos", "Cozinha"],
    "cha": ["Bebidas", "Alimentos"],
    "coquetel": ["Bebidas", "Presente"],
    "drinks": ["Bebidas", "Presente"],
    "whisky": ["Bebidas", "Presente"],
    "bar": ["Bebidas", "Presente"],
    "beber": ["Bebidas"],
    # Beauty
    "beleza": ["Perfumaria", "Corpo", "Face"],
    "maquiagem": ["Face", "Corpo"],
    "skincare": ["Face", "Corpo"],
    "perfume": ["Perfumaria"],
    "cabelo": ["Cabelo"],
    "spa": ["Corpo", "Perfumaria"],
    "relaxar": ["Corpo", "Perfumaria", "Quarto"],
    "meditacao": ["Corpo", "Quarto"],
    "massagem": ["Corpo", "Esportivo"],
    # Reading
    "ler": ["Papelaria", "Presente"],
    "leitura": ["Papelaria", "Presente"],
    "livro": ["Papelaria", "Presente"],
    "escrever": ["Papelaria"],
    "escritor": ["Papelaria"],
    # Fashion
    "moda": ["Roupas", "Calçados", "Acessórios"],
    "estilo": ["Roupas"],
    "sapato": ["Calçados"],
    "roupa": ["Roupas", "Camisetas"],
    # Home
    "decoracao": ["Decoração", "Quarto"],
    "casa": ["Decoração", "Utilidades Domésticas", "Quarto"],
    "jardim": ["Utilidades Domésticas"],
    "jardinagem": ["Utilidades Domésticas"],
    "planta": ["Decoração", "Utilidades Domésticas"],
    # Photo / Content
    "fotografia": ["Acessórios de Informática", "Presente"],
    "fotografar": ["Acessórios de Informática"],
    "foto": ["Acessórios de Informática"],
    "vlog": ["Acessórios de Informática", "Áudio"],
    "youtube": ["Acessórios de Informática", "Áudio"],
    # Travel
    "viagem": ["Roupas", "Calçados", "Acessórios"],
    "viajar": ["Calçados", "Acessórios", "Roupas"],
    "mochileiro": ["Esportivo", "Atividade ao ar livre"],
    # Pets
    "cachorro": ["Presente", "Acessórios"],
    "gato": ["Presente", "Acessórios"],
    "pet": ["Presente", "Acessórios"],
    # Art
    "pintura": ["Papelaria", "Presente"],
    "desenho": ["Papelaria"],
    "artesanato": ["Papelaria", "Presente"],
    # Entertainment
    "filme": ["Presente", "Alimentos"],
    "cinema": ["Presente", "Alimentos"],
    "series": ["Presente"],
    "festa": ["Bebidas", "Alimentos", "Presente"],
}

_HABIT_LABEL: dict[str, str] = {
    "cozinhar": "para quem ama cozinhar",
    "cozinha": "para quem ama cozinhar",
    "gastronomia": "para o amante de gastronomia",
    "chef": "para o chef de plantao",
    "churrasco": "para o mestre do churrasco",
    "confeitaria": "para quem ama confeitaria",
    "correr": "para quem ama corrida",
    "corrida": "para o corredor",
    "academia": "para quem malha",
    "musculacao": "para quem pratica musculacao",
    "futebol": "para o amante de futebol",
    "yoga": "para quem pratica yoga",
    "ciclismo": "para o ciclista",
    "bicicleta": "para o ciclista",
    "natacao": "para o nadador",
    "games": "para o gamer",
    "gamer": "para o gamer",
    "videogame": "para quem ama games",
    "xadrez": "para o estrategista",
    "tabuleiro": "para o amante de jogos",
    "ler": "para quem ama leitura",
    "leitura": "para o leitor",
    "livro": "para o amante de livros",
    "escrever": "para quem ama escrever",
    "musica": "para quem ama musica",
    "violao": "para o musico",
    "guitarra": "para o guitarrista",
    "piano": "para o pianista",
    "vinho": "para o sommelier",
    "cerveja": "para o apreciador de cervejas",
    "cafe": "para o amante de cafe",
    "cha": "para o apreciador de chas",
    "coquetel": "para o bartender",
    "camping": "para o aventureiro",
    "trilha": "para o amante de trilhas",
    "fotografia": "para o fotografo",
    "tecnologia": "para o amante de tecnologia",
    "programar": "para o programador",
    "jardinagem": "para quem ama jardim",
    "planta": "para quem ama plantas",
    "skincare": "para quem cuida da pele",
    "beleza": "para quem ama beleza",
    "maquiagem": "para quem ama maquiagem",
    "cachorro": "para quem ama pets",
    "gato": "para quem ama pets",
    "pintura": "para o artista",
    "desenho": "para o artista",
    "artesanato": "para quem ama artesanato",
    "decoracao": "para quem ama decoracao",
    "viagem": "para quem ama viajar",
    "viajar": "para o viajante",
    "mochileiro": "para o mochileiro",
    "cinema": "para o cinefilo",
    "filme": "para o cinefilo",
    "meditacao": "para quem pratica meditacao",
    "relaxar": "para quem ama relaxar",
    "massagem": "para quem ama bem-estar",
    "tenis": "para o tenista",
    "boxe": "para o praticante de lutas",
    "skate": "para o skatista",
    "surfe": "para o surfista",
    "esporte": "para quem ama esportes",
    "treinar": "para quem ama treinar",
}


def _extract_categories(habit: str) -> tuple[list[str], str]:
    """Map a habit text to catalog categories + friendly label."""
    tokens = re.findall(r"[a-z0-9]+", normalize_text(habit))
    tokens = [t for t in tokens if t not in HABIT_STOPWORDS and len(t) > 2]

    categories: list[str] = []
    label = "baseado nos seus interesses"

    for tok in tokens:
        if tok in _HABIT_CATEGORIES:
            for cat in _HABIT_CATEGORIES[tok]:
                if cat not in categories:
                    categories.append(cat)
            if tok in _HABIT_LABEL and label == "baseado nos seus interesses":
                label = _HABIT_LABEL[tok]

    return categories[:4], label


# ── AI-powered habit extraction (OpenAI) ─────────────────────────


def _extract_categories_ai(habits: list[str]) -> list[tuple[str, list[str], str]]:
    """
    Use GPT to analyze habits and return matching catalog categories.
    Returns list of (habit_text, categories, label) tuples.
    """
    from config import OPENAI_API_KEY, OPENAI_MODEL
    if not OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY not configured")

    import json
    from openai import OpenAI
    client = OpenAI(api_key=OPENAI_API_KEY)

    store = get_store()
    available_cats = [c["name"] for c in store.categories_with_counts(top_n=40)]
    cats_str = ", ".join(f"'{c}'" for c in available_cats)

    habits_text = "\n".join(f"{i+1}. {h}" for i, h in enumerate(habits))

    res = client.chat.completions.create(
        model=OPENAI_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "Voce e um sistema de recomendacao de presentes brasileiro.\n"
                    "Dado uma lista de habitos/interesses de uma pessoa, extraia as categorias "
                    "de produtos mais relevantes do catalogo.\n\n"
                    f"CATEGORIAS DISPONIVEIS NO CATALOGO:\n{cats_str}\n\n"
                    "Para CADA habito, retorne:\n"
                    "- categories: lista de 2-4 categorias do catalogo (use nomes EXATOS da lista)\n"
                    "- label: frase curta descritiva em portugues (ex: 'para quem ama cozinhar')\n\n"
                    "Responda APENAS com JSON valido no formato:\n"
                    '{"results": [{"habit": "...", "categories": ["...", "..."], "label": "..."}]}'
                ),
            },
            {"role": "user", "content": habits_text},
        ],
        response_format={"type": "json_object"},
        temperature=0.1,
    )

    data = json.loads(res.choices[0].message.content)
    results = data.get("results", [])

    habit_cats: list[tuple[str, list[str], str]] = []
    for i, habit in enumerate(habits):
        if i < len(results):
            r = results[i]
            cats = [c for c in r.get("categories", []) if c in available_cats][:4]
            label = r.get("label", "baseado nos seus interesses")
        else:
            cats = []
            label = "baseado nos seus interesses"
        habit_cats.append((habit, cats, label))

    return habit_cats


@bp.post("/api/recommend/gift")
def recommend_gift():
    t_total = time.perf_counter()
    body = request.get_json(silent=True) or {}

    habits: list[str] = body.get("habits", [])
    friend_name: str = (body.get("friend_name") or "").strip()
    budget: float | None = body.get("budget")
    use_ai: bool = body.get("use_ai", False)

    if not habits or not any(h.strip() for h in habits):
        return jsonify({"error": "Envie pelo menos 1 habito em 'habits'."}), 400

    habits = [h.strip() for h in habits[:GIFT_HABITS_MAX] if h.strip()]

    if budget is not None:
        try:
            budget = float(budget)
            if budget <= 0:
                budget = None
        except (ValueError, TypeError):
            budget = None

    store = get_store()
    timings: dict[str, Any] = {}
    extraction_method = "keywords"

    # Phase 1: Extract categories from habits
    if use_ai:
        try:
            t0 = time.perf_counter()
            habit_cats = _extract_categories_ai(habits)
            timings["ai_extract_ms"] = elapsed_ms(t0)
            extraction_method = "ai"
            log.info("AI extraction: %.1fms for %d habits", timings["ai_extract_ms"], len(habits))
        except Exception as e:
            log.warning("AI extraction failed, falling back to keywords: %s", e)
            t0 = time.perf_counter()
            habit_cats = []
            for habit in habits:
                cats, label = _extract_categories(habit)
                habit_cats.append((habit, cats, label))
            timings["extract_ms"] = elapsed_ms(t0)
            extraction_method = "keywords (AI fallback)"
    else:
        t0 = time.perf_counter()
        habit_cats: list[tuple[str, list[str], str]] = []
        for habit in habits:
            cats, label = _extract_categories(habit)
            habit_cats.append((habit, cats, label))
        timings["extract_ms"] = elapsed_ms(t0)

    # Phase 2: Collect and score products
    t0 = time.perf_counter()
    scored: dict[str, dict[str, Any]] = {}

    for habit_idx, (habit_text, cats, label) in enumerate(habit_cats):
        for cat in cats:
            pool = store._by_cat.get(cat, [])
            if not pool:
                continue

            if budget:
                filtered = [
                    p for p in pool
                    if p.get("effective_price") and p["effective_price"] <= budget
                ]
                if len(filtered) >= 3:
                    pool = filtered

            top = sorted(
                pool,
                key=lambda p: (
                    not p["is_available"],
                    -(p["stars"] or 0),
                    -(p["reviews"] or 0),
                ),
            )[:20]

            for rank, product in enumerate(top):
                pid = product["id"]
                pos_score = max(1, 20 - rank)

                if pid not in scored:
                    scored[pid] = {
                        "product": product,
                        "score": pos_score,
                        "habit": habit_text,
                        "label": label,
                        "habits_matched": {habit_idx},
                    }
                else:
                    scored[pid]["score"] += pos_score
                    scored[pid]["habits_matched"].add(habit_idx)

    timings["search_ms"] = elapsed_ms(t0)

    # Phase 3: Bonus scoring
    for entry in scored.values():
        n = len(entry["habits_matched"])
        if n > 1:
            entry["score"] += n * 8
        p = entry["product"]
        if p.get("is_available"):
            entry["score"] += 2
        if (p.get("stars") or 0) >= 4.0:
            entry["score"] += 1

    # Phase 4: Deduplicate and select with category diversity (round-robin)
    sorted_entries = sorted(scored.values(), key=lambda e: -e["score"])

    # Group top entries by their primary category
    seen_titles: set[str] = set()
    by_cat_bucket: dict[str, list[dict]] = {}
    for entry in sorted_entries:
        title_key = re.sub(r"\s+", " ", normalize_text(entry["product"].get("title", "")))[:40]
        if title_key in seen_titles:
            continue
        seen_titles.add(title_key)
        cat = entry["product"].get("category_name", "")
        by_cat_bucket.setdefault(cat, []).append(entry)

    # Round-robin across categories for diversity
    cat_iters = {cat: iter(entries) for cat, entries in by_cat_bucket.items()}
    # Order categories by their best score (highest first)
    cat_order = sorted(cat_iters.keys(),
                       key=lambda c: by_cat_bucket[c][0]["score"] if by_cat_bucket[c] else 0,
                       reverse=True)

    final: list[dict] = []
    while len(final) < GIFT_RESULTS_MAX:
        added_any = False
        for cat in cat_order:
            if len(final) >= GIFT_RESULTS_MAX:
                break
            it = cat_iters.get(cat)
            if it is None:
                continue
            entry = next(it, None)
            if entry is not None:
                final.append(entry)
                added_any = True
        if not added_any:
            break

    timings["total_ms"] = elapsed_ms(t_total)

    return jsonify({
        "strategy": "gift",
        "extraction_method": extraction_method,
        "friend_name": friend_name,
        "habits": habits,
        "keywords_extracted": {ht: cats for ht, cats, _ in habit_cats},
        "products": [
            {
                "product": e["product"],
                "inspiration": e["habit"],
                "reason": e["label"],
            }
            for e in final
        ],
        "found": len(final),
        "timings": timings,
    })


@bp.get("/api/health/gift")
def health_gift():
    store = get_store()
    return jsonify({
        "service": "gift",
        "status": "ok",
        "num_products": store.total,
        "habit_keywords": len(_HABIT_CATEGORIES),
    })
