"""
Bateria de testes: Cold-Start + Similar Items
"""
import sys, unicodedata
sys.path.insert(0, ".")
from data_store import get_store
from recommender import Recommender
from demographics import get_demographic_profile

store = get_store()
rec   = Recommender(store)

PASS = 0; FAIL = 0; rows = []

def bare(t):
    n = unicodedata.normalize("NFKD", t.lower())
    return "".join(c for c in n if not unicodedata.combining(c))

def check(name, errors, details=""):
    global PASS, FAIL
    ok = not errors
    if ok: PASS += 1
    else:  FAIL += 1
    rows.append((ok, name, errors, details))

# ═══════════════════════════════════════════════════════
# BLOCO 1: Perfis demograficos corretos
# ═══════════════════════════════════════════════════════
def test_profile(age, sex, region, expected_cats, forbidden_cats=None, label=""):
    p = get_demographic_profile(age, sex, region)
    cats = p["categories"]
    errors = []

    for ec in expected_cats:
        if not any(bare(ec) in bare(c) for c in cats[:5]):
            errors.append(f"cat esperada '{ec}' nao no top5: {cats[:5]}")

    if forbidden_cats:
        for fc in forbidden_cats:
            if any(bare(fc) in bare(c) for c in cats[:3]):
                errors.append(f"cat proibida '{fc}' no top3: {cats[:3]}")

    pmin = p["price_min"]; pmax = p["price_max"]
    if pmin <= 0:
        errors.append(f"price_min invalido: {pmin}")
    if pmax <= pmin:
        errors.append(f"price_max ({pmax}) <= price_min ({pmin})")

    check(label or f"Perfil {age}a {sex} {region}",
          errors,
          f"cats={cats[:4]} | R${pmin}-{pmax}")

test_profile(18, "M", "SP",
             expected_cats=["Esportivo", "Camisetas", "Calcados"],
             label="CS-01: 18M SP -> esportivo/camisetas/calcados")

test_profile(25, "F", "RJ",
             expected_cats=["Feminino", "Calcados"],   # Roupas fica em top-8, nao top-5
             label="CS-02: 25F RJ -> feminino/calcados")

test_profile(30, "M", "SP",
             expected_cats=["Bebidas", "Esportivo"],
             label="CS-03: 30M SP -> bebidas/esportivo")

test_profile(40, "F", "MG",
             expected_cats=["Presente", "Cozinha"],
             label="CS-04: 40F MG -> presente/cozinha")

test_profile(55, "M", "DF",
             expected_cats=["Presente", "Bebidas", "Cozinha"],
             label="CS-05: 55M DF -> presente/bebidas/cozinha")

test_profile(15, "M", "SP",
             expected_cats=["Infantil", "Esportivo"],
             label="CS-06: 15M SP -> infantil/esportivo")

test_profile(15, "F", "SP",
             expected_cats=["Infantil"],
             label="CS-07: 15F SP -> infantil")

# Preco por regiao
p_sp = get_demographic_profile(25, "M", "SP")
p_ce = get_demographic_profile(25, "M", "CE")
errs = []
if p_sp["price_max"] <= p_ce["price_max"]:
    errs.append(f"SP ({p_sp['price_max']}) deveria ter price_max > CE ({p_ce['price_max']})")
check("CS-08: SP tem price_max maior que CE", errs,
      f"SP={p_sp['price_max']} / CE={p_ce['price_max']}")

# ═══════════════════════════════════════════════════════
# BLOCO 2: Cold-start retorna produtos coerentes
# ═══════════════════════════════════════════════════════
def test_cold_start(age, sex, region, expected_cats, price_check=True, label=""):
    r = rec.cold_start(age, sex, region, k=16)
    prods = [x["product"] for x in r["products"]]
    errors = []

    if len(prods) < 8:
        errors.append(f"poucos produtos: {len(prods)} (esperado >= 8)")

    cats = [p["category_name"] for p in prods]
    for ec in expected_cats:
        if not any(bare(ec) in bare(c) for c in cats):
            errors.append(f"nenhum produto de '{ec}' nos resultados: {list(set(cats))[:5]}")

    if price_check:
        profile = get_demographic_profile(age, sex, region)
        pm = profile["price_max"]
        over = [p for p in prods if (p.get("effective_price") or 0) > pm * 1.1]  # 10% tolerancia
        if len(over) > 3:
            errors.append(f"{len(over)} produtos muito acima do preco max R${pm}")

    availables = [p for p in prods if p.get("is_available")]
    if len(availables) < len(prods) * 0.5:
        errors.append(f"muitos indisponiveis: {len(prods)-len(availables)}/{len(prods)}")

    check(label or f"ColdStart {age}a {sex} {region}",
          errors,
          f"{len(prods)} produtos | cats={list(set(cats))[:4]}")

test_cold_start(18, "M", "SP", ["Esportivo", "Camisetas"],
                label="CS-10: cold_start 18M SP -> esportivo/camisetas")

test_cold_start(25, "F", "RJ", ["Feminino", "Calcados"],
                label="CS-11: cold_start 25F RJ -> feminino/calcados")

test_cold_start(35, "M", "SP", ["Bebidas"],
                label="CS-12: cold_start 35M SP -> bebidas")

test_cold_start(45, "F", "MG", ["Presente", "Cozinha"],
                label="CS-13: cold_start 45F MG -> presente/cozinha")

test_cold_start(60, "M", "RS", ["Presente", "Bebidas"],
                label="CS-14: cold_start 60M RS -> presente/bebidas")

test_cold_start(14, "M", "SP", ["Infantil", "Esportivo"],
                label="CS-15: cold_start 14M SP -> infantil/esportivo")

# ═══════════════════════════════════════════════════════
# BLOCO 3: Similar Items
# ═══════════════════════════════════════════════════════
def test_similar(product_id, label, same_cat=True, min_results=4):
    source = store.get_by_id(product_id)
    if not source:
        check(label, [f"produto {product_id} nao encontrado"])
        return
    src_cat = source["category_name"]
    src_title = source["title"]

    similars = store.get_similar(product_id, k=8)
    errors = []

    if len(similars) < min_results:
        errors.append(f"poucos similares: {len(similars)} (esperado >= {min_results})")

    if same_cat:
        in_cat = [p for p in similars if p["category_name"] == src_cat]
        if len(in_cat) < 2:
            errors.append(f"menos de 2 similares na mesma cat '{src_cat}': {[p['category_name'] for p in similars[:4]]}")

    dups = len(similars) - len({p["id"] for p in similars})
    if dups > 0:
        errors.append(f"{dups} produtos duplicados nos similares")

    if any(p["id"] == product_id for p in similars):
        errors.append("produto original aparece nos proprios similares")

    check(label, errors,
          f"fonte=[{src_cat}] {src_title[:40]} | sim_cats={[p['category_name'] for p in similars[:3]]}")

# Pega IDs reais de produtos de diferentes categorias
boneca_id   = store.search("boneca", per_page=1)["products"][0]["id"]
vinho_id    = store.search("vinho tinto", per_page=1)["products"][0]["id"]
tenis_id    = store.search("tenis corrida", per_page=1)["products"][0]["id"]
perfume_id  = store.search("perfume masculino", per_page=1)["products"][0]["id"]
cafeteira_id= store.search("cafeteira", per_page=1)["products"][0]["id"]
fone_id     = store.search("fone bluetooth", per_page=1)["products"][0]["id"]

test_similar(boneca_id,    "SI-01: similares de boneca -> outras bonecas/brinquedos")
test_similar(vinho_id,     "SI-02: similares de vinho tinto -> outros vinhos")
test_similar(tenis_id,     "SI-03: similares de tenis corrida -> outros tenis")
test_similar(perfume_id,   "SI-04: similares de perfume masculino -> outros perfumes")
test_similar(cafeteira_id, "SI-05: similares de cafeteira -> outras cafeteiras/cozinha")
test_similar(fone_id,      "SI-06: similares de fone bluetooth -> outros fones")

# Produto inexistente
r_inv = rec.similar_items("id_inexistente_xyz")
errs = [] if "error" in r_inv else ["deveria retornar error para id invalido"]
check("SI-07: id invalido -> retorna error gracioso", errs)

# ═══════════════════════════════════════════════════════
# BLOCO 4: Cobertura de categorias no cold-start
# ═══════════════════════════════════════════════════════
# Garante que cold_start retorna produtos disponiveis (is_available=True)
r = rec.cold_start(25, "M", "SP", k=20)
prods = [x["product"] for x in r["products"]]
avail = [p for p in prods if p.get("is_available")]
check("CV-01: cold_start retorna produtos disponiveis",
      [] if len(avail) >= len(prods) * 0.7 else [f"apenas {len(avail)}/{len(prods)} disponiveis"],
      f"{len(avail)}/{len(prods)} disponiveis")

# Garante que cold_start nao retorna produtos sem preco
sem_preco = [p for p in prods if not p.get("effective_price")]
check("CV-02: cold_start sem produtos sem preco",
      [] if len(sem_preco) == 0 else [f"{len(sem_preco)} produtos sem effective_price"],
      f"{len(sem_preco)} sem preco")

# Garante diversidade de categorias (nao so uma categoria)
cats_set = {p["category_name"] for p in prods}
check("CV-03: cold_start tem diversidade de categorias (>=3)",
      [] if len(cats_set) >= 3 else [f"apenas {len(cats_set)} categorias: {cats_set}"],
      f"{len(cats_set)} categorias distintas")

# ═══════════════════════════════════════════════════════
# RESULTADO FINAL
# ═══════════════════════════════════════════════════════
print()
print("=" * 72)
print(f"  RESULTADO: {PASS} OK  /  {FAIL} FAIL  de {PASS+FAIL} testes")
print("=" * 72)
for ok, name, errors, details in rows:
    status = "OK  " if ok else "FAIL"
    print(f"  {status}  {name}")
    if details and ok:
        print(f"         {details}")
    if errors:
        for e in errors:
            print(f"         !! {e}")
    print()
