"""
Curadoria extrema — cobre gênero, idade, busca, chat e similares.
"""
import sys, re, unicodedata
sys.path.insert(0, ".")
from data_store import get_store, _normalise_text
from recommender import Recommender

store = get_store()
rec   = Recommender(store)

BAD_F = {"feminino","feminina","femininos","femininas","mulher","mulheres","dama","buque","rosas","bouquet"}
BAD_M = {"masculino","masculina","masculinos","masculinas","homem","homens"}
CHILD = {"bebe","recem","nascido","infantil","menino","menina"}
M_DEF = {"Camisetas","Camisas","Masculino"}
F_OK  = {"feminino","feminina","unissex","unisex","mulher","dama"}
SHOE  = {"tenis","sapato","sandalia","bota","chinelo","calcado","roupa","camiseta","vestido"}

PASS = 0; FAIL = 0; rows = []

def bare(t):
    n = unicodedata.normalize("NFKD", t.lower())
    return "".join(c for c in n if not unicodedata.combining(c))

def toks(t):
    return set(re.findall(r"[a-z]+", bare(t)))

def check(label, errors, note=""):
    global PASS, FAIL
    ok = not errors
    if ok: PASS += 1
    else:  FAIL += 1
    rows.append((ok, label, errors, note))

# ════════════════════════════════════════════════════════
# 1. GÊNERO E IDADE — 21 perfis
# ════════════════════════════════════════════════════════
def audit_gender(age, sex, region):
    r = rec.cold_start(age, sex, region, k=20)
    errs = []
    for x in r["products"]:
        p   = x["product"]
        t   = p["title"]
        cat = p["category_name"]
        tk  = toks(t)
        if sex == "M" and tk & BAD_F:
            errs.append(f"FEMININO [{cat}] {t[:45]}")
        if sex == "F":
            if tk & BAD_M:
                errs.append(f"MASCULINO [{cat}] {t[:45]}")
            if cat in M_DEF and not (tk & F_OK):
                errs.append(f"CAMISETA-SEM-GENERO [{cat}] {t[:45]}")
        if age >= 18 and tk & CHILD:
            errs.append(f"CRIANCA-P-ADULTO [{cat}] {t[:45]}")
    check(f"Genero/Idade: {age}a {sex} {region}", errs)

for age in [14, 18, 25, 30, 45, 55, 65]:
    for sex in ["M", "F"]:
        audit_gender(age, sex, "SP")
for combo in [(25,"F","RJ"), (30,"M","MG"), (45,"F","DF"), (60,"M","RS"), (20,"F","CE")]:
    audit_gender(*combo)

# ════════════════════════════════════════════════════════
# 2. COLD-START — categorias corretas por perfil
# ════════════════════════════════════════════════════════
def cs_cats(age, sex, region, must, label):
    r   = rec.cold_start(age, sex, region, k=20)
    got = {x["product"]["category_name"] for x in r["products"]}
    missing = [c for c in must if not any(bare(c) in bare(g) for g in got)]
    check(label, [f"falta: {m}" for m in missing], f"cats={sorted(got)[:5]}")

cs_cats(18, "M", "SP", ["Esportivo"],          "CS: 18M SP tem Esportivo")
cs_cats(25, "F", "RJ", ["Feminino","Calcados"], "CS: 25F RJ tem Feminino/Calcados")
cs_cats(30, "M", "SP", ["Bebidas"],             "CS: 30M SP tem Bebidas")
cs_cats(45, "F", "MG", ["Presente","Cozinha"],  "CS: 45F MG tem Presente/Cozinha")
cs_cats(55, "M", "DF", ["Bebidas","Presente"],  "CS: 55M DF tem Bebidas/Presente")
cs_cats(14, "M", "SP", ["Esportivo"],           "CS: 14M SP tem Esportivo")

# Cold-start: diversidade e qualidade
for lbl, age, sex, reg in [
    ("CS-qualidade: 20 produtos 18M SP", 18, "M", "SP"),
    ("CS-qualidade: 20 produtos 30F SP", 30, "F", "SP"),
    ("CS-qualidade: 20 produtos 45M SP", 45, "M", "SP"),
]:
    r = rec.cold_start(age, sex, reg, k=20)
    prods = [x["product"] for x in r["products"]]
    errs = []
    if len(prods) < 10:
        errs.append(f"poucos produtos: {len(prods)}")
    sem_preco = [p for p in prods if not p.get("effective_price")]
    if sem_preco:
        errs.append(f"{len(sem_preco)} sem preco")
    cats = {p["category_name"] for p in prods}
    if len(cats) < 3:
        errs.append(f"pouca diversidade: {cats}")
    check(lbl, errs, f"{len(prods)} prods, {len(cats)} cats")

# ════════════════════════════════════════════════════════
# 3. BUSCA — 20 queries
# ════════════════════════════════════════════════════════
def srch(query, must_cat=None, must_word=None, must_not=None, label=""):
    r = store.search(query, page=1, per_page=5)
    prods  = r["products"]
    errs   = []
    cats   = [p["category_name"] for p in prods]
    titles = [bare(p["title"]) for p in prods[:3]]
    if not prods:
        errs.append("zero resultados")
    if must_cat and not any(bare(must_cat) in bare(c) for c in cats[:4]):
        errs.append(f"cat esperada={must_cat}, got={cats[:3]}")
    if must_word and not any(bare(must_word) in t for t in titles):
        errs.append(f"palavra '{must_word}' ausente no top3")
    if must_not:
        for t in titles:
            if bare(must_not) in t:
                errs.append(f"proibido '{must_not}': {t[:40]}")
    check(label or f"Busca: {query}", errs,
          f"{r['found']} results | {[p['title'][:28] for p in prods[:2]]}")

srch("boneca",            "Brinquedos", "boneca",   "calcinha",  "Busca: boneca -> brinquedos, nao calcinha")
srch("quero uma boneca",  "Brinquedos", "boneca",   "calcinha",  "Busca: quero uma boneca -> boneca")
srch("vinho rose",        "Bebidas",    "vinho",    None,        "Busca: vinho rose -> bebidas")
srch("vinho tinto seco",  "Bebidas",    "vinho",    None,        "Busca: vinho tinto -> bebidas")
srch("tenis corrida",     "Calcados",   None,       None,        "Busca: tenis corrida -> calcados")
srch("perfume masculino", "Perfumaria", "perfume",  None,        "Busca: perfume masculino -> perfumaria")
srch("cafeteira",         "Cozinha",    "cafeteira",None,        "Busca: cafeteira -> cozinha")
srch("fone bluetooth",    None,         "fone",     None,        "Busca: fone bluetooth")
srch("cerveja artesanal", "Bebidas",    None,       None,        "Busca: cerveja artesanal -> bebidas")
srch("mochila feminina",  None,         "mochila",  None,        "Busca: mochila feminina")
srch("chocolate",         None,         "chocolate",None,        "Busca: chocolate")
srch("relogio",           None,         None,       None,        "Busca: relogio (algum resultado)")
srch("kit churrasco",     None,         None,       None,        "Busca: kit churrasco")
srch("roupa feminina",    "Roupas",     None,       None,        "Busca: roupa feminina -> roupas")
srch("whisky",            "Bebidas",    None,       None,        "Busca: whisky -> bebidas")
srch("presente para mae", None,         None,       None,        "Busca: presente para mae (nao vazio)")
srch("tenis infantil",    "Infantil",   None,       None,        "Busca: tenis infantil -> infantil")
srch("livro",             None,         None,       None,        "Busca: livro (algum resultado)")
srch("vinho rose!",       "Bebidas",    "vinho",    None,        "Busca: vinho rose! (pontuacao ignorada)")
srch("cafeteira nespresso","Cozinha",   "cafeteira",None,        "Busca: cafeteira nespresso")

# ════════════════════════════════════════════════════════
# 4. PIPELINE CHAT (sem GPT real)
# ════════════════════════════════════════════════════════
def sim_chat(msg, gpt_q, age=25, pm=None, cat="", child_cats=None):
    if child_cats is None:
        child_cats = []
    if age <= 12:
        child_cats = ["Brinquedos", "Infantil", "Bebe"]
        if not any(w in bare(msg) for w in SHOE):
            cat = "Brinquedos"
    raw = rec.search(msg, page=1, per_page=30)
    sp  = [{"product": p} for p in raw["products"]]
    seen= {x["product"]["id"] for x in sp}
    if gpt_q and bare(gpt_q) != bare(msg):
        for p in rec.search(gpt_q, per_page=30)["products"]:
            if p["id"] not in seen:
                sp.append({"product": p}); seen.add(p["id"])
    cpp = 120 if pm else 30
    for fc in (child_cats if child_cats else ([cat] if cat else [])):
        for p in store.get_by_category(fc, page=1, per_page=cpp)["products"]:
            if p["id"] not in seen:
                sp.append({"product": p}); seen.add(p["id"])
    if pm:
        ib = [x for x in sp
              if (x["product"].get("effective_price") or 0) <= pm
              and x["product"].get("effective_price") is not None]
        if len(ib) >= 4:
            sp = ib
    if cat or child_cats:
        pl, sp2 = [], set()
        for c in ([cat] + child_cats):
            cl = c.lower()
            if cl and cl not in sp2: pl.append(cl); sp2.add(cl)
        def prio(x):
            cn = x["product"].get("category_name", "").lower()
            try:    return pl.index(cn)
            except: return 99
        sp = sorted([x for x in sp if prio(x) < 99], key=prio) + \
             [x for x in sp if prio(x) == 99]
    return [x["product"] for x in sp[:8]]

def chat_check(msg, gpt_q, age=25, pm=None, cat="", child=None,
               must_cat=None, must_not=None, label=""):
    prods = sim_chat(msg, gpt_q, age, pm, cat, child)
    errs  = []
    cats  = [p["category_name"] for p in prods]
    titles= [bare(p["title"]) for p in prods[:3]]
    if not prods:
        errs.append("zero resultados")
    if must_cat and not any(bare(must_cat) in bare(c) for c in cats[:4]):
        errs.append(f"cat={must_cat} ausente, got={cats[:3]}")
    if must_not:
        for t in titles:
            if bare(must_not) in t:
                errs.append(f"proibido '{must_not}': {t[:40]}")
    if pm:
        over = [p for p in prods if (p.get("effective_price") or 0) > pm]
        if over:
            errs.append(f"{len(over)} acima R${pm}: {over[0]['title'][:30]}")
    check(label, errs, f"cats={cats[:3]}")

chat_check("quero uma boneca",         "boneca",         25, None, "Brinquedos", [],
           "Brinquedos", "calcinha",   "Chat: quero uma boneca -> boneca, nao calcinha")
chat_check("vinho rose para presente", "vinho rose",     25, None, "Bebidas",    [],
           "Bebidas",    None,         "Chat: vinho rose -> bebidas")
chat_check("presente crianca 5 anos ate R$80", "brinquedo crianca", 5, 80.0,
           "Brinquedos", ["Brinquedos","Infantil","Bebe"],
           "Brinquedos", "tenis infantil", "Chat: crianca 5 anos R$80 -> brinquedos")
chat_check("perfume masculino ate R$100","perfume",      25, 100, "Perfumaria", [],
           "Perfumaria", None,         "Chat: perfume ate R$100")
chat_check("roupa feminina ate R$100", "roupa feminina", 25, 100, "Roupas",     [],
           "Roupas",     None,         "Chat: roupa feminina ate R$100")
chat_check("tenis infantil menino",    "tenis infantil",  7, None, "Infantil",  [],
           "Infantil",   None,         "Chat: tenis infantil menino -> infantil")
chat_check("mochila ate R$200",        "mochila",        25, 200, "",           [],
           None,         None,         "Chat: mochila ate R$200 (sem estouro preco)")
chat_check("presente para mae",        "presente mae",   25, None, "",          [],
           None,         None,         "Chat: presente para mae (nao vazio)")
chat_check("cerveja artesanal",        "cerveja",        30, None, "Bebidas",   [],
           "Bebidas",    None,         "Chat: cerveja artesanal -> bebidas")
chat_check("boneca para minha filha",  "boneca",          8, None, "Infantil",  [],
           "Brinquedos", None,         "Chat: boneca filha (GPT=Infantil) -> forcado Brinquedos")
chat_check("perfume ate R$50",         "perfume",        25,  50, "Perfumaria", [],
           "Perfumaria", None,         "Chat: perfume ate R$50 (dentro orcamento)")
chat_check("presente para crianca menina ate R$60","brinquedo menina",9,60,
           "Brinquedos",["Brinquedos","Infantil","Bebe"],
           "Brinquedos", None,         "Chat: menina 9 anos R$60 -> brinquedos")

# ════════════════════════════════════════════════════════
# 5. SIMILAR ITEMS — 10 categorias
# ════════════════════════════════════════════════════════
def sim_check(query, label):
    src_list = store.search(query, per_page=1)["products"]
    if not src_list:
        check(label, [f"produto '{query}' nao encontrado"])
        return
    src   = src_list[0]
    sims  = store.get_similar(src["id"], k=8)
    errs  = []
    if len(sims) < 4:
        errs.append(f"poucos similares: {len(sims)}")
    if src["id"] in {p["id"] for p in sims}:
        errs.append("produto-fonte nos proprios similares")
    in_cat = [p for p in sims if p["category_name"] == src["category_name"]]
    if len(in_cat) < 2:
        errs.append(f"< 2 na mesma cat '{src['category_name']}': {[p['category_name'] for p in sims[:3]]}")
    dups = len(sims) - len({p["id"] for p in sims})
    if dups:
        errs.append(f"{dups} ids duplicados")
    check(label, errs,
          f"src=[{src['category_name']}] {src['title'][:35]} | sims={[p['category_name'] for p in sims[:3]]}")

sim_check("boneca",            "Similar: boneca -> brinquedos")
sim_check("vinho tinto",       "Similar: vinho tinto -> bebidas")
sim_check("tenis corrida",     "Similar: tenis corrida -> calcados")
sim_check("cafeteira",         "Similar: cafeteira -> cozinha")
sim_check("perfume masculino", "Similar: perfume masculino -> perfumaria")
sim_check("fone bluetooth",    "Similar: fone bluetooth -> audio")
sim_check("mochila",           "Similar: mochila -> acessorios")
sim_check("chocolate",         "Similar: chocolate -> alimentos")
sim_check("roupa feminina",    "Similar: roupa feminina -> roupas")
sim_check("kit churrasco",     "Similar: kit churrasco -> mesma categoria")

# ════════════════════════════════════════════════════════
# RESULTADO
# ════════════════════════════════════════════════════════
print()
print("=" * 72)
print(f"  RESULTADO TOTAL: {PASS} OK  /  {FAIL} FAIL  de {PASS+FAIL} testes")
print("=" * 72)

sections = [
    ("GENERO/IDADE (21 perfis)",    [r for r in rows if r[1].startswith("Genero")]),
    ("COLD-START CATEGORIAS",       [r for r in rows if r[1].startswith("CS-cats") or r[1].startswith("CS-qual")]),
    ("BUSCA (20 queries)",          [r for r in rows if r[1].startswith("Busca")]),
    ("CHAT PIPELINE (12 casos)",    [r for r in rows if r[1].startswith("Chat")]),
    ("SIMILAR ITEMS (10 produtos)", [r for r in rows if r[1].startswith("Similar")]),
]
for sec, sec_rows in sections:
    ok_n   = sum(1 for r in sec_rows if r[0])
    fail_n = sum(1 for r in sec_rows if not r[0])
    print(f"\n  [{sec}]  {ok_n} OK / {fail_n} FAIL")
    for ok, label, errs, note in sec_rows:
        st = "OK  " if ok else "FAIL"
        print(f"    {st}  {label}")
        for e in errs:
            print(f"            !! {e}")
        if ok and note:
            print(f"            {note[:80]}")
