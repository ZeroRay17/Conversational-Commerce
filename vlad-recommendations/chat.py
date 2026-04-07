"""
Conversational layer powered by GPT-4o-mini.
Extracts user intent from natural language, feeds into the recommendation engine,
and formats a consultive response.

Improvements:
- P0: Dynamic category prompt built from DataStore (cached once per process).
- P1: LRU-style extract_profile cache (max 256 entries, FIFO eviction, MD5 key).
- P1: format_response accepts optional conversation history for context.
"""

import os
import re
import json
import time
import hashlib
import unicodedata
from openai import OpenAI

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

MODEL = "gpt-4o-mini"

# ---------------------------------------------------------------------------
# P0 – Dynamic category cache
# ---------------------------------------------------------------------------
_dynamic_cats_cache: str | None = None


def _get_dynamic_cats() -> str:
    """Return a comma-separated category string fetched from the DataStore.
    The result is computed once and cached for the lifetime of the process.
    Falls back to the original hardcoded list if the DataStore is unavailable.
    """
    global _dynamic_cats_cache
    if _dynamic_cats_cache is not None:
        return _dynamic_cats_cache

    try:
        from data_store import get_store  # local import to avoid circular deps
        cats = get_store().categories_with_counts(top_n=25)
        # cats is expected to be a list of (category_name, count) tuples or dicts
        if cats and isinstance(cats[0], (list, tuple)):
            names = [str(c[0]) for c in cats]
        elif cats and isinstance(cats[0], dict):
            names = [str(c.get("name", c.get("category", ""))) for c in cats]
        else:
            names = [str(c) for c in cats]
        _dynamic_cats_cache = ", ".join(f"'{n}'" for n in names if n)
    except Exception:
        # Fallback to original hardcoded list
        _dynamic_cats_cache = (
            "'Brinquedos', 'Infantil', 'Bebê', 'Bebidas', 'Calçados', 'Acessórios', "
            "'Esportivo', 'Roupas', 'Camisetas', 'Cozinha', 'Masculino', 'Feminino', "
            "'Presente', 'Perfumaria', 'Alimentos'"
        )

    return _dynamic_cats_cache


# ---------------------------------------------------------------------------
# P1 – Extract-profile cache
# ---------------------------------------------------------------------------
_extract_cache: dict[str, dict] = {}
_CACHE_MAX = 256
_cache_stats: dict[str, int] = {"hits": 0, "misses": 0}


def _normalize(text: str) -> str:
    """Lowercase, strip accents, collapse whitespace."""
    nfkd = unicodedata.normalize("NFKD", text.lower())
    no_accents = "".join(c for c in nfkd if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", no_accents).strip()


def _cache_key(text: str) -> str:
    return hashlib.md5(_normalize(text).encode("utf-8")).hexdigest()


def _cache_get(key: str) -> dict | None:
    return _extract_cache.get(key)


def _cache_put(key: str, value: dict) -> None:
    if len(_extract_cache) >= _CACHE_MAX:
        # FIFO eviction: remove the oldest inserted key
        oldest_key = next(iter(_extract_cache))
        del _extract_cache[oldest_key]
    _extract_cache[key] = value


# ---------------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------------

def _ms(t0: float) -> float:
    return round((time.perf_counter() - t0) * 1000, 2)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def cache_stats() -> dict[str, int]:
    """Return a copy of the extract_profile cache hit/miss counters."""
    return dict(_cache_stats)


def extract_profile(user_text: str) -> tuple[dict, float]:
    """
    Use GPT to extract demographic + intent data from free text.
    Returns (extracted_data, elapsed_ms).

    Results are cached by the MD5 hash of the normalised message.
    Cache hits return elapsed_ms=0.0.
    """
    key = _cache_key(user_text)
    cached = _cache_get(key)
    if cached is not None:
        _cache_stats["hits"] += 1
        return cached, 0.0

    _cache_stats["misses"] += 1
    t0 = time.perf_counter()

    dynamic_cats = _get_dynamic_cats()

    res = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "Voce e um extrator de dados de e-commerce brasileiro. "
                    "Extraia as seguintes chaves em JSON:\n"
                    "- age (idade do usuario ou da pessoa para quem ele quer comprar, numero inteiro)\n"
                    "- sex (M ou F - do usuario ou de quem vai receber o produto)\n"
                    "- region (sigla do estado brasileiro, ex: SP, RJ, MG. Se nao souber, use SP)\n"
                    "- query (PALAVRAS-CHAVE do produto OBRIGATORIAMENTE EM PORTUGUES BRASILEIRO "
                    "para buscar no catalogo de produtos. "
                    "NUNCA traduza para ingles. NUNCA use palavras em ingles. "
                    "Exemplos corretos: 'boneca' (NAO 'doll'), 'vinho rose' (NAO 'rose wine'), "
                    "'mochila feminina' (NAO 'female backpack'), 'tenis corrida' (NAO 'running shoes'), "
                    "'chocolate presente', 'perfume masculino', 'relogio', 'cafeteira'. "
                    "Use EXATAMENTE as palavras que o usuario brasileiro digitou ou seus sinonimos em portugues.)\n"
                    "- price_max (preco maximo mencionado, apenas numero, ou null)\n"
                    f"- category (categoria do produto no catalogo. Use EXATAMENTE uma dessas: "
                    f"{dynamic_cats}. "
                    "REGRAS DE CATEGORIA: "
                    "crianca/filho/filha/menino/menina/bebe + idade <= 12 → SEMPRE 'Infantil' ou 'Brinquedos'; "
                    "boneca/carrinho/lego/brinquedo → 'Brinquedos'; "
                    "vinho/cerveja/whisky/bebida → 'Bebidas'; "
                    "tenis/sapato/sandalia/chinelo → 'Calçados'; "
                    "perfume/creme/hidratante → 'Perfumaria'; "
                    "presente generico sem faixa etaria especifica → 'Presente'. "
                    "Use null se nao souber.)\n"
                    "Se nao encontrar a informacao, use valores padrao: age=25, sex=M, region=SP.\n"
                    "IMPORTANTE: O campo 'query' DEVE estar em portugues brasileiro. "
                    "Repita as palavras do usuario se ja estiverem em portugues.\n"
                    "Responda APENAS com JSON valido."
                ),
            },
            {"role": "user", "content": user_text},
        ],
        response_format={"type": "json_object"},
        temperature=0.1,
    )

    data = json.loads(res.choices[0].message.content)
    elapsed = _ms(t0)

    _cache_put(key, data)
    return data, elapsed


def format_response(
    user_text: str,
    products: list,
    profile: dict,
    history: list[dict] | None = None,
) -> tuple[str, float]:
    """
    Use GPT to create a consultive recommendation response.
    Returns (formatted_text, elapsed_ms).

    Parameters
    ----------
    user_text : str
        The current user message.
    products : list
        Ranked product list from the recommendation engine.
    profile : dict
        Extracted user profile (age, sex, region, …).
    history : list[dict] | None
        Optional conversation history. Each entry is a dict with keys
        'role' ('user' | 'assistant') and 'content' (str).
        The last 6 messages (3 exchanges) are injected between the system
        prompt and the current user message to provide conversational context.
    """
    t0 = time.perf_counter()

    # Build product context for GPT
    prod_lines = []
    for i, p in enumerate(products[:8], 1):
        prod = p.get("product", p)
        title = prod.get("title", "")[:80]
        price = prod.get("effective_price", 0)
        stars = prod.get("stars", 0)
        cat = prod.get("category_name", "")
        prod_lines.append(f"{i}. {title} | ${price} | {stars}* | {cat}")

    product_context = "\n".join(prod_lines)

    system_msg = {
        "role": "system",
        "content": (
            "Voce e o 'Vlad Expert', um consultor de compras inteligente. "
            "Sua missao e recomendar produtos de forma profissional e amigavel.\n\n"
            "REGRAS:\n"
            "1. Responda em portugues brasileiro\n"
            "2. Seja breve e direto (maximo 150 palavras)\n"
            "3. Use markdown para formatacao\n"
            "4. Mencione os top 3 produtos com preco e por que sao bons\n"
            "5. Considere o perfil do usuario (idade, sexo, regiao)\n"
            "6. De uma dica final personalizada\n"
            "7. NUNCA recomende produtos adultos ou inapropriados\n\n"
            f"PERFIL DO USUARIO: idade={profile.get('age')}, "
            f"sexo={profile.get('sex')}, regiao={profile.get('region')}\n\n"
            f"PRODUTOS ENCONTRADOS:\n{product_context}"
        ),
    }

    # Build messages array: system → history context → current user message
    messages: list[dict] = [system_msg]

    if history:
        # Keep only the last 6 entries (3 user+assistant exchanges)
        context_messages = history[-6:]
        for entry in context_messages:
            role = entry.get("role", "user")
            content = entry.get("content", "")
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content})

    messages.append({"role": "user", "content": user_text})

    res = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        temperature=0.7,
    )

    text = res.choices[0].message.content
    elapsed = _ms(t0)
    return text, elapsed
