import os
import json
import pickle
import math
import re
import pandas as pd
from openai import OpenAI

# =========================
# Feature flag via .env
# =========================
def env_bool(name: str, default: bool = False) -> bool:
    v = (os.getenv(name) or "").strip().lower()
    if v in ("1", "true", "t", "yes", "y", "on"):
        return True
    if v in ("0", "false", "f", "no", "n", "off"):
        return False
    return default

USE_OPENAI = env_bool("USE_OPENAI", default=True)
print(f"⚙️ DEBUG: USE_OPENAI={USE_OPENAI}")

# =========================
# Catálogo CSV
# =========================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CATALOGO_PATH = os.path.join(BASE_DIR, "catalogo_produtos.csv")
_CATALOGO_DF = None

def load_catalogo():
    global _CATALOGO_DF
    if _CATALOGO_DF is not None:
        return _CATALOGO_DF

    if not os.path.exists(CATALOGO_PATH):
        print(f"❌ DEBUG: Catálogo não encontrado: {CATALOGO_PATH}")
        _CATALOGO_DF = pd.DataFrame([])
        return _CATALOGO_DF

    df = pd.read_csv(CATALOGO_PATH)
    for col in ["source", "item_id", "title", "category_key", "permalink", "condition"]:
        if col in df.columns:
            df[col] = df[col].astype(str)

    df["price"] = pd.to_numeric(df.get("price", 0), errors="coerce").fillna(0.0)
    df["sold_quantity"] = pd.to_numeric(df.get("sold_quantity", 0), errors="coerce").fillna(0).astype(int)

    _CATALOGO_DF = df
    print(f"✅ DEBUG: Catálogo carregado: {len(df)} itens")
    return df

# =========================
# Load ML model (Olist)
# =========================
print("\n" + "=" * 60)
print("🚀 DEBUG: INICIANDO AGENTE OLIST (ML + CSV + OpenAI opcional)")

try:
    MODEL_PATH = os.path.join(BASE_DIR, "data", "modelo_expert.pkl")
    with open(MODEL_PATH, "rb") as f:
        ml_package = pickle.load(f)

    ml_model = ml_package["modelo"]
    le_state = ml_package["le_state"]
    le_cat = ml_package["le_cat"]
    features_cols = ml_package["features"]
    medias_treino = ml_package["medias"]

    print(f"✅ DEBUG: Modelo carregado: {features_cols}")
except Exception as e:
    print(f"❌ DEBUG: Falha ao carregar modelo: {e}")
    ml_model = None

print("=" * 60 + "\n")

# =========================
# Utils
# =========================
def _safe_float(x):
    try:
        if x is None:
            return None
        if isinstance(x, (int, float)):
            return float(x)
        s = str(x).strip().replace(".", "").replace(",", ".")
        return float(s)
    except Exception:
        return None

def _tokenize(text: str):
    text = (text or "").lower()
    text = re.sub(r"[^a-z0-9áéíóúàâêôãõç\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return [t for t in text.split(" ") if len(t) >= 3]

# =========================
# Intent routing
# =========================
INTENT_CATEGORY_OVERRIDES = [
    (["notebook", "laptop", "macbook"], "computers_accessories"),
    (["pc", "computador", "desktop"], "computers_accessories"),
    (["celular", "smartphone", "iphone", "galaxy", "motorola", "samsung"], "telephony"),
    (["guarda roupa", "guarda-roupa", "armario", "armário", "roupeiro"], "furniture_decor"),
    (["cadeira", "home office", "homeoffice", "mesa escritorio", "mesa escritório"], "office_furniture"),
    (["airfryer", "cafeteira", "liquidificador", "panela", "aspirador"], "housewares"),
]

def force_category_by_intent(query: str):
    q = (query or "").lower()
    for kws, cat in INTENT_CATEGORY_OVERRIDES:
        if any(k in q for k in kws):
            return cat
    return None

NOTEBOOK_ACCESSORY_TERMS = [
    "ssd", "hd", "hdd", "nvme", "m.2", "m2", "sata",
    "memoria", "memória", "ram", "ddr4", "ddr5",
    "teclado", "mouse", "touchpad", "carregador", "fonte",
    "cabo", "adaptador", "hub", "case", "capa", "mochila",
    "suporte", "base", "cooler", "ventoinha", "pasta termica", "pasta térmica",
    "tela", "display", "bateria", "dobradica", "dobradiça",
]

def is_notebook_device_intent(query: str) -> bool:
    q = (query or "").lower()
    if not any(k in q for k in ["notebook", "laptop", "macbook"]):
        return False
    if any(term in q for term in NOTEBOOK_ACCESSORY_TERMS):
        return False
    return True

def title_matches_intent(title: str, query: str) -> bool:
    q = (query or "").lower()
    t = (title or "").lower()

    if any(k in q for k in ["notebook", "laptop", "macbook"]):
        if is_notebook_device_intent(q):
            if not any(k in t for k in ["notebook", "laptop", "macbook"]):
                return False
            if any(term in t for term in NOTEBOOK_ACCESSORY_TERMS):
                return False
            if any(w in t for w in ["mesa", "suporte", "base", "apoio"]):
                return False
            return True
        return True

    if any(k in q for k in ["celular", "smartphone", "iphone", "galaxy", "motorola", "samsung"]):
        return any(k in t for k in ["celular", "smartphone", "iphone", "galaxy", "motorola", "samsung"])

    return True

# =========================
# ML prediction
# =========================
def get_ml_prediction(uf, price, installments, weight_g=None, volume_cm3=None):
    if ml_model is None:
        return []

    try:
        uf_upper = uf.upper() if uf else "SP"
        est_cod = int(le_state.transform([uf_upper])[0]) if uf_upper in le_state.classes_ else int(le_state.transform(["SP"])[0])

        peso_final = float(weight_g) if weight_g else float(medias_treino["product_weight_g"])
        vol_final = float(volume_cm3) if volume_cm3 else float(medias_treino["product_volume_cm3"])

        dados_input = {
            "customer_state_enc": est_cod,
            "price": float(price),
            "freight_value": float(price * 0.25) if peso_final > 10000 else float(price * 0.15),
            "product_weight_g": peso_final,
            "payment_installments": int(installments or 1),
            "product_volume_cm3": vol_final,
        }

        input_df = pd.DataFrame([dados_input])[features_cols]
        probs = ml_model.predict_proba(input_df)[0]
        ranking = sorted(zip(le_cat.classes_, probs), key=lambda x: x[1], reverse=True)
        return ranking[:3]
    except Exception:
        return []

# =========================
# Catalog selection
# =========================
def pick_best_products(df: pd.DataFrame, category_key: str, query: str, max_price: float, k: int = 3):
    if df is None or df.empty:
        return []

    sub = df[df["category_key"] == str(category_key)].copy()
    if sub.empty:
        sub = df.copy()

    sub = sub[sub["price"] <= float(max_price)].copy()
    if sub.empty:
        return []

    # piso para notebook-aparelho
    if is_notebook_device_intent(query):
        sub = sub[sub["price"] >= max(900.0, 0.45 * float(max_price))].copy()
        if sub.empty:
            return []

    sub = sub[sub["title"].apply(lambda x: title_matches_intent(str(x), query))].copy()
    if sub.empty:
        return []

    q_tokens = set(_tokenize(query))

    def score(row):
        title_tokens = set(_tokenize(row["title"]))
        overlap = len(q_tokens & title_tokens)
        price_fit = 1.0 - min(1.0, abs(float(row["price"]) - float(max_price)) / float(max_price))
        pop = math.log1p(int(row.get("sold_quantity", 0) or 0))
        return (2.0 * overlap) + (1.0 * price_fit) + (0.25 * pop)

    sub["score"] = sub.apply(score, axis=1)
    sub = sub.sort_values("score", ascending=False).head(k)
    return sub.to_dict(orient="records")

# =========================
# Extraction
# =========================
def _extract_fallback(user_text: str) -> dict:
    t = user_text.strip().lower()

    # suporta "até 4000", "por 4000", "de 4000 reais", "4000 reais"
    price = None
    m = re.search(r"(?:até|ate|no máximo|max(?:imo)?|por|de)\s*(?:r\$)?\s*([\d\.\,]+)", t, flags=re.I)
    if m:
        price = _safe_float(m.group(1))
    else:
        m2 = re.search(r"(?:r\$)?\s*([\d\.\,]+)\s*(?:reais|rs)\b", t, flags=re.I)
        if m2:
            price = _safe_float(m2.group(1))

    uf = "SP"
    m3 = re.search(r"\b([A-Z]{2})\b", user_text.strip())
    if m3:
        uf = m3.group(1).upper()

    # query limpa
    q = user_text.strip()
    q = re.sub(r"(até|ate|no máximo|max(?:imo)?|por|de)\s*(r\$)?\s*[\d\.\,]+\s*(reais|rs)?", "", q, flags=re.I)
    q = re.sub(r"r\$\s*[\d\.\,]+", "", q, flags=re.I)
    q = re.sub(r"\b[\d\.\,]+\b", "", q)
    q = re.sub(r"\b(reais|rs)\b", "", q, flags=re.I)
    q = re.sub(r"\s+", " ", q).strip()

    if len(q) < 3:
        q = user_text.strip()

    return {"query": q, "uf": uf, "price": price, "installments": 1, "weight_g": None, "volume_cm3": None}

def extract_with_openai(user_text: str) -> dict:
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    extract_prompt = """
Extraia do texto os campos: query, uf, price, installments, weight_g e volume_cm3.
REGRAS:
- query deve ser curta e limpa, sem preço (ex: "notebook para estudar", "celular samsung", "fone bluetooth").
- uf: se não for mencionado, use "SP".
- price: teto de preço (número). Se não houver, null.
- installments: se não houver, 1.
- Se o usuário disser 'kg' ou 'quilos', converta para gramas (ex: 30kg = 30000).
- Se der dimensões (ex: 50x50x50), calcule o volume em cm3.
- Responda APENAS JSON puro.
"""
    res = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "system", "content": extract_prompt}, {"role": "user", "content": user_text}],
        response_format={"type": "json_object"},
        temperature=0,
    )
    return json.loads(res.choices[0].message.content)

# =========================
# Response formatting
# =========================
def local_response(query: str, price: float, products: list, recs: list):
    lines = []
    lines.append(f"🛒 Recomendações para **{query}** (até **R$ {float(price):.2f}**)")
    if recs:
        lines.append("")
        lines.append(f"**Categorias prováveis (Olist):** {', '.join([f'`{c}` {p*100:.1f}%' for c,p in recs])}")
    lines.append("")
    lines.append("| Produto | Preço | Link |")
    lines.append("|---|---:|---|")
    for it in products[:3]:
        lines.append(f"| {it['title']} | R$ {float(it['price']):.2f} | [Ver produto]({it['permalink']}) |")
    return "\n".join(lines)

def format_with_openai(user_text: str, query: str, uf: str, price: float, recs: list, products: list):
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    products_json = json.dumps(products, ensure_ascii=False)

    system_prompt = f"""
Você é o 'Vlad Expert', consultor de compras.
Sua função é apresentar recomendações com excelente experiência.

REGRAS CRÍTICAS:
- Você SÓ pode recomendar itens listados em PRODUTOS_JSON.
- Para cada produto recomendado, use EXATAMENTE o campo "permalink".
- NÃO invente URLs, NÃO crie link de busca.

FORMATO:
1) Título curto e amigável
2) Tabela Markdown:
| Produto | Preço | Por que combina | Link |
3) 1 pergunta curta para refinar (marca, uso, preferência).

DADOS:
- UF: {uf}
- Teto: {price}
- Query: {query}
- Ranking Olist (top3): {recs}

PRODUTOS_JSON:
{products_json}
"""
    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": user_text}],
        temperature=0.3,
    )
    return resp.choices[0].message.content

# =========================
# Main chat
# =========================
def chat(user_text: str):
    print("\n" + "!" * 20 + " FASE 1: EXTRAÇÃO " + "!" * 20)

    # 1) Entidades
    if USE_OPENAI:
        try:
            entities = extract_with_openai(user_text)
        except Exception as e:
            print("❌ DEBUG: OpenAI falhou na extração. Fallback regex. ERRO:", e)
            entities = _extract_fallback(user_text)
    else:
        entities = _extract_fallback(user_text)

    print(f"📦 DEBUG: entities={entities}")

    query = (entities.get("query") or user_text).strip()
    uf = (entities.get("uf") or "SP").strip().upper()
    price = _safe_float(entities.get("price"))
    installments = int(_safe_float(entities.get("installments")) or 1)
    weight_g = _safe_float(entities.get("weight_g"))
    volume_cm3 = _safe_float(entities.get("volume_cm3"))

    if price is None:
        return "Me diga um teto de preço (ex: **até R$ 4000**) para eu retornar links diretos."

    # 2) ML (Olist)
    print("\n" + "!" * 20 + " FASE 2: ML (OLIST) " + "!" * 20)
    recs = get_ml_prediction(uf, price, installments, weight_g, volume_cm3)

    # 3) Categoria final (intenção > ML)
    forced_cat = force_category_by_intent(query)
    top_cat = forced_cat or (recs[0][0] if recs else "")
    print(f"🎯 DEBUG: forced_cat={forced_cat} | ml_top={(recs[0][0] if recs else None)} | top_cat={top_cat}")

    # 4) Catálogo
    print("\n" + "!" * 20 + " FASE 3: CATÁLOGO " + "!" * 20)
    df = load_catalogo()
    products = pick_best_products(df, top_cat, query, float(price), k=3)

    # regra: notebook-aparelho não vira peça
    if is_notebook_device_intent(query) and not products:
        return (
            f"Não encontrei **notebooks (aparelho)** no catálogo até **R$ {float(price):.2f}**.\n\n"
            "Isso indica que o CSV não tem notebooks-aparelho suficientes. Rode o gerador de catálogo com queries específicas "
            "(ex: 'notebook lenovo ideapad', 'notebook acer aspire', 'notebook dell inspiron')."
        )

    if not products:
        return f"Não encontrei itens no catálogo para **{query}** até **R$ {float(price):.2f}**."

    # 5) Resposta final
    print("\n" + "!" * 20 + " FASE 4: RESPOSTA " + "!" * 20)

    if USE_OPENAI:
        try:
            return format_with_openai(user_text, query, uf, float(price), recs, products)
        except Exception as e:
            print("❌ DEBUG: OpenAI falhou na resposta. Fallback local. ERRO:", e)

    return local_response(query, float(price), products, recs)
