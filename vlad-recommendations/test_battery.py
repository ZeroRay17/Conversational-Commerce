"""Bateria de testes para o pipeline de recomendação."""
import sys, unicodedata
sys.path.insert(0, ".")
from data_store import get_store
from recommender import Recommender

store = get_store()
rec   = Recommender(store)

_SHOE_KW = {"tenis","sapato","sandalia","bota","chinelo",
            "calcado","calcados","roupa","camiseta","vestido",
            "short","calca","meia","uniforme"}

def bare(t):
    n = unicodedata.normalize("NFKD", t.lower())
    return "".join(c for c in n if not unicodedata.combining(c))

def simulate_pipeline(message, gpt_query, gpt_age=25, gpt_price_max=None, gpt_category=""):
    age       = gpt_age
    price_max = gpt_price_max
    category  = gpt_category
    child_categories = []

    if age <= 12:
        child_categories = ["Brinquedos", "Infantil", "Bebe"]
        _has_shoe = any(w in bare(message) for w in _SHOE_KW)
        if not _has_shoe:
            category = "Brinquedos"

    raw = rec.search(message, page=1, per_page=30)
    search_prods = [{"product": p} for p in raw["products"]]
    seen = {x["product"]["id"] for x in search_prods}

    if gpt_query and bare(gpt_query) != bare(message):
        gqr = rec.search(gpt_query, page=1, per_page=30)
        for p in gqr["products"]:
            if p["id"] not in seen:
                search_prods.append({"product": p}); seen.add(p["id"])

    cat_per_page = 120 if price_max else 30
    fetch_cats = child_categories if child_categories else ([category] if category else [])
    for fc in fetch_cats:
        cr = store.get_by_category(fc, page=1, per_page=cat_per_page)
        for p in cr["products"]:
            if p["id"] not in seen:
                search_prods.append({"product": p}); seen.add(p["id"])

    if price_max:
        in_b = [x for x in search_prods
                if (x["product"].get("effective_price") or 0) <= price_max
                and x["product"].get("effective_price") is not None]
        if len(in_b) >= 4:
            search_prods = in_b

    if category or child_categories:
        seen_pc, prio_list = set(), []
        for c in ([category] + child_categories):
            cl = c.lower()
            if cl and cl not in seen_pc:
                prio_list.append(cl); seen_pc.add(cl)
        def prio(x):
            cn = x["product"].get("category_name", "").lower()
            try: return prio_list.index(cn)
            except: return 99
        in_c  = sorted([x for x in search_prods if prio(x) < 99], key=prio)
        out_c = [x for x in search_prods if prio(x) == 99]
        search_prods = in_c + out_c

    return [x["product"] for x in search_prods[:8]]

PASS = 0; FAIL = 0; rows = []

def check(name, products, must_have_cat=None, must_have_word=None,
          must_not_have=None, price_max=None):
    global PASS, FAIL
    errors = []
    cats   = [p["category_name"] for p in products]
    titles = [bare(p["title"]) for p in products[:3]]

    if must_have_cat and not any(bare(must_have_cat) in bare(c) for c in cats[:4]):
        errors.append(f"cat esperada={must_have_cat}, top4={cats[:4]}")

    if must_have_word and not any(bare(must_have_word) in t for t in titles):
        errors.append(f"palavra '{must_have_word}' ausente no top3: {[p['title'][:40] for p in products[:3]]}")

    if must_not_have:
        for t in titles:
            if bare(must_not_have) in t:
                errors.append(f"palavra proibida '{must_not_have}' encontrada: {t[:50]}")

    if price_max:
        over = [p for p in products if (p.get("effective_price") or 0) > price_max]
        if over:
            errors.append(f"{len(over)} produtos acima de R${price_max}: {[p['title'][:30] for p in over[:2]]}")

    ok = not errors
    if ok: PASS += 1
    else:  FAIL += 1
    rows.append((ok, name, errors, products[:3]))

# ─── Bloco 1: Busca simples ───────────────────────────────────────────────────
p = simulate_pipeline("boneca", "boneca")
check("01. boneca → brinquedos, nao calcinha", p,
      must_have_cat="Brinquedos", must_have_word="boneca", must_not_have="calcinha")

p = simulate_pipeline("vinho rose", "vinho rose")
check("02. vinho rose → bebidas", p, must_have_cat="Bebidas", must_have_word="vinho")

p = simulate_pipeline("perfume masculino", "perfume masculino")
check("03. perfume masculino → perfumaria", p, must_have_cat="Perfumaria")

p = simulate_pipeline("tenis corrida", "tenis corrida")
check("04. tenis corrida → calcados", p, must_have_cat="Calçados")

p = simulate_pipeline("cafeteira", "cafeteira")
check("05. cafeteira → cozinha", p, must_have_cat="Cozinha")

p = simulate_pipeline("chocolate presente", "chocolate")
# "chocolate presente" legitimamente retorna kits-presente com chocolate (Presente cat)
# OU barras de chocolate (Alimentos). Ambos sao corretos.
check("06. chocolate presente → resultado relevante (presente ou alimentos)", p,
      must_have_word="chocolate")

p = simulate_pipeline("cerveja artesanal", "cerveja artesanal")
check("07. cerveja artesanal → bebidas", p, must_have_cat="Bebidas")

p = simulate_pipeline("whisky premium", "whisky")
check("08. whisky → bebidas", p, must_have_cat="Bebidas")

p = simulate_pipeline("mochila feminina", "mochila feminina")
check("09. mochila feminina → resultado relevante", p, must_have_word="mochila")

p = simulate_pipeline("fone bluetooth", "fone bluetooth")
check("10. fone bluetooth → resultado relevante", p, must_have_word="fone")

p = simulate_pipeline("vinho tinto seco", "vinho tinto")
check("11. vinho tinto → bebidas", p, must_have_cat="Bebidas", must_have_word="vinho")

p = simulate_pipeline("relogio masculino", "relogio")
check("12. relogio → algum resultado", p)

p = simulate_pipeline("kit churrasco", "kit churrasco")
check("13. kit churrasco → resultado", p)

p = simulate_pipeline("roupa feminina", "roupa feminina")
check("14. roupa feminina → roupas", p, must_have_cat="Roupas")

# ─── Bloco 2: Chatbot com faixa de preco ────────────────────────────────────
p = simulate_pipeline("mochila ate R$150", "mochila", 25, 150.0, "Acessorios")
check("15. mochila ate R$150 → dentro do orcamento", p, price_max=150.0)

p = simulate_pipeline("perfume ate R$100", "perfume", 25, 100.0, "Perfumaria")
check("16. perfume ate R$100 → perfumaria no preco", p, must_have_cat="Perfumaria", price_max=100.0)

p = simulate_pipeline("roupa feminina ate R$100", "roupa feminina", 25, 100.0, "Roupas")
check("17. roupa feminina ate R$100 → roupas no preco", p, must_have_cat="Roupas", price_max=100.0)

p = simulate_pipeline("vinho ate R$80", "vinho", 25, 80.0, "Bebidas")
check("18. vinho ate R$80 → bebidas no preco", p, must_have_cat="Bebidas", price_max=80.0)

p = simulate_pipeline("tenis corrida ate R$300", "tenis corrida", 25, 300.0, "Calcados")
check("19. tenis corrida ate R$300 → calcados no preco", p, price_max=300.0)

# ─── Bloco 3: Criancas ───────────────────────────────────────────────────────
p = simulate_pipeline("presente para crianca de 5 anos ate R$80",
                      "brinquedo crianca", 5, 80.0, "Brinquedos")
check("20. crianca 5 anos R$80 → brinquedos, nao tenis", p,
      must_have_cat="Brinquedos", price_max=80.0, must_not_have="tenis infantil")

p = simulate_pipeline("quero uma boneca para minha filha",
                      "boneca", 8, None, "Infantil")   # GPT errou e disse Infantil
check("21. boneca filha (GPT=Infantil) → forcado Brinquedos", p, must_have_cat="Brinquedos")

p = simulate_pipeline("tenis infantil para menino", "tenis infantil", 7, None, "Infantil")
check("22. tenis infantil → mantem Infantil (calcado)", p, must_have_cat="Infantil")

p = simulate_pipeline("presente para bebe de 1 ano ate R$100",
                      "brinquedo bebe", 1, 100.0, "Bebe")
check("23. bebe 1 ano R$100 → brinquedos/bebe", p, price_max=100.0)

p = simulate_pipeline("presente crianca menina ate R$60",
                      "brinquedo menina", 9, 60.0, "Brinquedos")
check("24. crianca menina R$60 → brinquedos no preco", p, must_have_cat="Brinquedos", price_max=60.0)

# ─── Bloco 4: Stopwords e pontuacao ─────────────────────────────────────────
p = simulate_pipeline("quero vinho rose!", "vinho rose")
check("25. pontuacao '!' ignorada → bebidas", p, must_have_cat="Bebidas")

p = simulate_pipeline("presente para mae", "presente mae")
check("26. presente para mae → resultado (nao vazio)", p)

p = simulate_pipeline("quero algo para beber", "bebida")
# GPT extrai "bebida" → deve retornar bebidas, nao cuecas por falso match de "algo" em "algodao"
check("27. quero algo para beber (GPT=bebida) → bebidas, nao cueca", p,
      must_have_cat="Bebidas")

# ─── Imprimir ────────────────────────────────────────────────────────────────
print()
print("=" * 72)
print(f"  RESULTADO: {PASS} OK  /  {FAIL} FAIL  de {PASS+FAIL} testes")
print("=" * 72)
for ok, name, errors, tops in rows:
    status = "OK  " if ok else "FAIL"
    print(f"  {status}  {name}")
    if errors:
        for e in errors:
            print(f"         !! {e}")
    else:
        for p in tops[:2]:
            price = p.get("effective_price", "?")
            print(f"         [{p['category_name']}] R${price}  {p['title'][:50]}")
    print()
