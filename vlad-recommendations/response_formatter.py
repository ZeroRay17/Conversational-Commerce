"""
Template-based response formatter for chat recommendations.

Replaces the OpenAI format_response call with deterministic templates.
The LLM was being used purely to write 150 words of natural text around
a product list — this can be done locally with feature-driven templates
and controlled variation.

Benefits:
- Zero cost per request (was ~400-700 ms + OpenAI tokens)
- Deterministic output (easy to test, no hallucination risk)
- Locale-controlled (guaranteed Brazilian Portuguese)
- Instant response (< 1 ms)
- Variety via rotating lead phrases and feature-based reasons

Fallback LLM can still be used as a feature flag if a product team wants
richer narrative — but it's no longer required for a functional chat.
"""

from __future__ import annotations

import hashlib
import random
from typing import Any


# ═══════════════════════════════════════════════════════════════════
#  Lead phrases (opening lines) — rotated by deterministic hash
# ═══════════════════════════════════════════════════════════════════

_LEADS_GENERIC = [
    "Encontrei ótimas sugestões para você!",
    "Separei alguns presentes que podem te interessar.",
    "Aqui estão algumas recomendações selecionadas:",
    "Olha só o que eu achei pra você:",
    "Tenho boas opções aqui, dá uma olhada:",
]

_LEADS_BY_OCCASION: dict[str, list[str]] = {
    "aniversario": [
        "Um aniversário merece algo especial. Veja essas sugestões:",
        "Para marcar o aniversário, achei esses presentes:",
        "Presente de aniversário na medida certa:",
    ],
    "dia_das_maes": [
        "Para o Dia das Mães, separei opções bem especiais:",
        "A mãe merece! Olha essas sugestões:",
        "Presente perfeito para o Dia das Mães:",
    ],
    "dia_dos_pais": [
        "Para o Dia dos Pais, selecionei boas pedidas:",
        "Presente de Dia dos Pais com cara de acerto:",
    ],
    "natal": [
        "Natal chegando! Olha essas sugestões:",
        "Presente de Natal sem dor de cabeça, olha só:",
    ],
    "namoro": [
        "Para o seu amor, achei esses presentes:",
        "Romântico e certeiro — dá uma olhada:",
    ],
    "casamento": [
        "Para o casal, tenho estas sugestões:",
        "Presente de casamento na medida:",
    ],
}

_LEADS_WITH_RECIPIENT = {
    "filha": "Para sua filha, separei:",
    "filho": "Para seu filho, olha essas opções:",
    "mae": "Para a sua mãe, achei:",
    "mãe": "Para a sua mãe, achei:",
    "pai": "Para o seu pai, tenho essas sugestões:",
    "esposa": "Para sua esposa, dá uma olhada:",
    "esposo": "Para seu esposo, olha essas opções:",
    "marido": "Para o seu marido, selecionei:",
    "namorada": "Para sua namorada, separei:",
    "namorado": "Para seu namorado, olha só:",
    "amigo": "Para seu amigo, tenho estas opções:",
    "amiga": "Para sua amiga, olha essas sugestões:",
    "irma": "Para sua irmã, separei:",
    "irmã": "Para sua irmã, separei:",
    "irmao": "Para seu irmão, tenho estas opções:",
    "irmão": "Para seu irmão, tenho estas opções:",
    "avo": "Para a pessoa especial, olha só:",
    "tio": "Para seu tio, achei boas opções:",
    "tia": "Para sua tia, achei boas opções:",
    "sobrinho": "Para seu sobrinho, olha só:",
    "sobrinha": "Para sua sobrinha, olha só:",
}


# ═══════════════════════════════════════════════════════════════════
#  Feature-driven reason generators
# ═══════════════════════════════════════════════════════════════════


def _format_price(price: float | None) -> str:
    if price is None:
        return "consultar preço"
    return f"R$ {price:.2f}".replace(".", ",")


def _product_reason(product: dict[str, Any]) -> str:
    """
    Build a 1-line reason explaining why this product is a good pick.
    Pure feature-based: rating, availability, category fit, discount.
    """
    reasons: list[str] = []

    stars = product.get("stars") or 0
    reviews = product.get("reviews") or 0
    if stars >= 4.5 and reviews >= 50:
        reasons.append(f"⭐ {stars} ({reviews} avaliações)")
    elif stars >= 4.0:
        reasons.append(f"⭐ {stars} estrelas")

    original = product.get("original_price")
    effective = product.get("effective_price")
    if original and effective and original > effective * 1.05:
        discount = round((1 - effective / original) * 100)
        if discount >= 10:
            reasons.append(f"{discount}% off")

    if product.get("is_available"):
        reasons.append("pronta entrega")

    return " · ".join(reasons) if reasons else ""


def _product_line(idx: int, item: dict[str, Any]) -> str:
    """Format a single product line for the response."""
    prod = item.get("product", item)
    title = (prod.get("title") or "Produto")[:80]
    price = _format_price(prod.get("effective_price"))
    reason = _product_reason(prod)
    cat = prod.get("category_name", "")

    bits = [f"**{idx}. {title}** — {price}"]
    if cat:
        bits.append(f"_{cat}_")
    if reason:
        bits.append(reason)
    return "  \n".join(bits)


# ═══════════════════════════════════════════════════════════════════
#  Tip generator (closing line based on intent)
# ═══════════════════════════════════════════════════════════════════


def _closing_tip(profile: dict[str, Any], num_products: int) -> str:
    """Generate a personalized closing tip."""
    budget = profile.get("price_max")
    category = profile.get("category")
    occasion = profile.get("occasion")
    age = profile.get("age")

    tips: list[str] = []

    if budget and num_products > 0:
        tips.append(
            f"💰 Todas as opções estão dentro do orçamento de R$ {budget:.0f}."
        )
    if category:
        tips.append(f"🎯 Foquei em **{category}** pelo seu pedido.")
    if occasion == "aniversario":
        tips.append("🎂 Se precisar, posso ajustar o filtro para algo mais específico.")
    if age is not None and age <= 12:
        tips.append("👶 Selecionei itens adequados à faixa etária.")

    if not tips:
        tips.append("💡 Clique em qualquer produto para ver similares.")

    return tips[0]


# ═══════════════════════════════════════════════════════════════════
#  Main formatter
# ═══════════════════════════════════════════════════════════════════


def format_response_local(
    user_text: str,
    products: list[dict[str, Any]],
    profile: dict[str, Any],
    *,
    max_products_in_response: int = 3,
) -> str:
    """
    Build a markdown response without calling any LLM.

    Uses:
    - Lead phrase based on occasion / recipient / fallback
    - Top-K product lines with feature-based reasons
    - Closing tip based on intent (budget, age, category)

    Deterministic variation: the lead phrase is picked using a hash of
    (user_text + first product id) so the same query returns the same
    phrase but different queries get variety.
    """
    if not products:
        return (
            "Não encontrei produtos que combinem com o que você pediu. 😕  \n"
            "Tente descrever de outra forma — por exemplo, mencione um hábito, "
            "uma categoria ou um orçamento específico."
        )

    # ── Pick lead phrase ──────────────────────────────────────────
    recipient = (profile.get("recipient") or "").lower()
    occasion = profile.get("occasion")

    if recipient and recipient in _LEADS_WITH_RECIPIENT:
        lead = _LEADS_WITH_RECIPIENT[recipient]
    elif occasion and occasion in _LEADS_BY_OCCASION:
        leads = _LEADS_BY_OCCASION[occasion]
        lead = _pick_deterministic(leads, user_text)
    else:
        lead = _pick_deterministic(_LEADS_GENERIC, user_text)

    # ── Build product lines ───────────────────────────────────────
    top_products = products[:max_products_in_response]
    product_lines = "\n\n".join(
        _product_line(i, item) for i, item in enumerate(top_products, 1)
    )

    # ── Closing tip ───────────────────────────────────────────────
    tip = _closing_tip(profile, len(products))

    # ── Assemble ──────────────────────────────────────────────────
    response = f"{lead}\n\n{product_lines}\n\n{tip}"
    return response


def _pick_deterministic(options: list[str], seed: str) -> str:
    """Deterministic pick from a list based on a hash of seed."""
    if not options:
        return ""
    h = int(hashlib.md5(seed.encode()).hexdigest(), 16)
    return options[h % len(options)]


# ═══════════════════════════════════════════════════════════════════
#  Empty state / error messages
# ═══════════════════════════════════════════════════════════════════


def format_empty(reason: str = "") -> str:
    """Response when no products found."""
    base = (
        "Hmm, não encontrei nada que combine com o que você descreveu. 🤔  \n"
        "Me dá mais detalhes? Por exemplo:\n"
        "- Para quem é o presente (idade, sexo)\n"
        "- Qual seu orçamento\n"
        "- Algum interesse ou hobby da pessoa"
    )
    if reason:
        return f"{base}\n\n_{reason}_"
    return base


def format_service_unavailable() -> str:
    """Response when LLM fallback failed."""
    return (
        "Nosso assistente de IA está temporariamente indisponível, "
        "mas ainda consigo te ajudar! Tente descrever o presente "
        "com palavras-chave como categoria, idade e orçamento."
    )
