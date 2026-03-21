"""
Conversational layer powered by GPT-4o-mini.
Extracts user intent from natural language, feeds into the recommendation engine,
and formats a consultive response.
"""

import os
import json
import time
from openai import OpenAI

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

MODEL = "gpt-4o-mini"


def _ms(t0: float) -> float:
    return round((time.perf_counter() - t0) * 1000, 2)


def extract_profile(user_text: str) -> tuple[dict, float]:
    """
    Use GPT to extract demographic + intent data from free text.
    Returns (extracted_data, elapsed_ms).
    """
    t0 = time.perf_counter()

    res = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "Voce e um extrator de dados de e-commerce. "
                    "Extraia as seguintes chaves em JSON:\n"
                    "- age (idade do usuario ou da pessoa para quem ele quer comprar, numero inteiro)\n"
                    "- sex (M ou F - do usuario ou de quem vai receber o produto)\n"
                    "- region (sigla do estado brasileiro, ex: SP, RJ, MG. Se nao souber, use SP)\n"
                    "- query (o que o usuario quer buscar, em ingles, ex: 'doll', 'laptop', 'headphones')\n"
                    "- price_max (preco maximo mencionado, apenas numero, ou null)\n"
                    "Se nao encontrar a informacao, use valores padrao: age=25, sex=M, region=SP.\n"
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
    return data, elapsed


def format_response(user_text: str, products: list, profile: dict) -> tuple[str, float]:
    """
    Use GPT to create a consultive recommendation response.
    Returns (formatted_text, elapsed_ms).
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

    res = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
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
            },
            {"role": "user", "content": user_text},
        ],
        temperature=0.7,
    )

    text = res.choices[0].message.content
    elapsed = _ms(t0)
    return text, elapsed
