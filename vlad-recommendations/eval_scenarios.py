"""
B1.1 — Avaliação de Cenários Predefinidos
Testa a lógica do sistema com cenários conhecidos, sem precisar de dados reais de usuários.

Uso:
    python eval_scenarios.py
    python eval_scenarios.py --verbose
    python eval_scenarios.py --endpoint http://localhost:5001

Métricas geradas:
    - Scenario Pass Rate    : % de cenários que passam todos os critérios  (meta: >85%)
    - Category Accuracy     : % que acerta a categoria esperada            (meta: >90%)
    - Price Compliance      : % de produtos dentro do budget               (meta: >95%)
    - Top-3 Precision       : % dos top-3 da categoria esperada            (meta: >70%)
    - Min Results Met       : % de cenários com N mínimo de resultados     (meta: >95%)
"""

import sys
import json
import time
import argparse
import requests
from dataclasses import dataclass, field

# ── Cenários de teste ─────────────────────────────────────────────
SCENARIOS = [
    {
        "id": "child_toy_budget",
        "msg": "Presente pra minha filha de 8 anos ate R$100",
        "expect_categories": ["Brinquedos", "Infantil"],
        "expect_price_max": 100,
        "expect_min_results": 4,
        "expect_sex": "F",
        "expect_age_range": [5, 12],
    },
    {
        "id": "wine_romantic",
        "msg": "Vinho tinto para um jantar romantico",
        "expect_categories": ["Bebidas"],
        "expect_price_max": None,
        "expect_min_results": 3,
        "expect_sex": None,
    },
    {
        "id": "running_shoes_male",
        "msg": "Tenis de corrida masculino",
        "expect_categories": ["Calçados", "Esportivo"],
        "expect_sex": "M",
        "expect_min_results": 4,
    },
    {
        "id": "perfume_female_budget",
        "msg": "Perfume feminino ate R$150",
        "expect_categories": ["Perfumaria", "Feminino"],
        "expect_price_max": 150,
        "expect_sex": "F",
        "expect_min_results": 3,
    },
    {
        "id": "baby_gift",
        "msg": "Presente para bebe recem nascido",
        "expect_categories": ["Bebê", "Infantil", "Brinquedos"],
        "expect_age_range": [0, 2],
        "expect_min_results": 3,
    },
    {
        "id": "sports_generic",
        "msg": "Equipamentos para academia musculacao",
        "expect_categories": ["Esportivo"],
        "expect_min_results": 4,
    },
    {
        "id": "kitchen_gift",
        "msg": "Presente para quem gosta de cozinhar",
        "expect_categories": ["Cozinha", "Presente", "Utilidades Domésticas"],
        "expect_min_results": 4,
    },
    {
        "id": "beer_cheap",
        "msg": "Cerveja artesanal ate R$50",
        "expect_categories": ["Bebidas", "Alimentos"],
        "expect_price_max": 50,
        "expect_min_results": 2,
    },
    {
        "id": "sneakers_child",
        "msg": "Tenis para crianca de 6 anos",
        "expect_categories": ["Calçados", "Infantil"],
        "expect_age_range": [4, 10],
        "expect_min_results": 3,
    },
    {
        "id": "generic_present",
        "msg": "Sugestao de presente para homem de 30 anos",
        "expect_categories": ["Presente", "Masculino", "Bebidas", "Esportivo"],
        "expect_sex": "M",
        "expect_age_range": [25, 40],
        "expect_min_results": 4,
    },
]


@dataclass
class ScenarioResult:
    scenario_id: str
    passed: bool
    category_ok: bool
    price_ok: bool
    min_results_ok: bool
    top3_precision: float
    extracted_category: str
    extracted_sex: str | None
    extracted_age: int | None
    extracted_price_max: float | None
    num_products: int
    elapsed_ms: float
    failures: list[str] = field(default_factory=list)


def evaluate_scenario(scenario: dict, endpoint: str, verbose: bool = False) -> ScenarioResult:
    url = f"{endpoint}/api/chat"
    t0 = time.perf_counter()
    try:
        resp = requests.post(url, json={"message": scenario["msg"], "format": False}, timeout=30)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        return ScenarioResult(
            scenario_id=scenario["id"], passed=False,
            category_ok=False, price_ok=True, min_results_ok=False,
            top3_precision=0.0, extracted_category="ERROR",
            extracted_sex=None, extracted_age=None, extracted_price_max=None,
            num_products=0, elapsed_ms=round((time.perf_counter() - t0) * 1000, 1),
            failures=[f"Request failed: {e}"],
        )

    elapsed = round((time.perf_counter() - t0) * 1000, 1)
    profile = data.get("profile_extracted", {})
    products = data.get("products", [])

    extracted_cat   = (profile.get("category") or "").strip()
    extracted_sex   = profile.get("sex")
    extracted_age   = profile.get("age")
    extracted_pmax  = profile.get("price_max")

    failures = []

    # ── Category check ────────────────────────────────────────────
    expect_cats = scenario.get("expect_categories", [])
    expect_cats_norm = [c.lower() for c in expect_cats]
    category_ok = extracted_cat.lower() in expect_cats_norm if expect_cats else True
    # Also check if top-3 products are from expected categories
    top3 = [item.get("product", item) for item in products[:3]]
    top3_in_cat = sum(
        1 for p in top3
        if any(
            (p.get("category_name") or "").lower() == ec
            for ec in expect_cats_norm
        )
    )
    top3_precision = top3_in_cat / len(top3) if top3 else 0.0

    if not category_ok:
        failures.append(
            f"Category: expected one of {expect_cats}, got '{extracted_cat}'"
        )

    # ── Price compliance ──────────────────────────────────────────
    price_max = scenario.get("expect_price_max")
    if price_max:
        over_budget = [
            p.get("product", p).get("effective_price", 0)
            for item in products
            for p in [item.get("product", item)]
            if p.get("effective_price") and p["effective_price"] > price_max
        ]
        price_ok = len(over_budget) == 0
        if not price_ok:
            failures.append(
                f"Price: {len(over_budget)} products over R${price_max} "
                f"(e.g. R${over_budget[0]:.0f})"
            )
    else:
        price_ok = True

    # ── Min results ───────────────────────────────────────────────
    min_r = scenario.get("expect_min_results", 1)
    min_results_ok = len(products) >= min_r
    if not min_results_ok:
        failures.append(f"Results: got {len(products)}, expected >= {min_r}")

    # ── Sex check ─────────────────────────────────────────────────
    expect_sex = scenario.get("expect_sex")
    if expect_sex and extracted_sex and extracted_sex != expect_sex:
        failures.append(f"Sex: expected {expect_sex}, got {extracted_sex}")

    # ── Age check ─────────────────────────────────────────────────
    age_range = scenario.get("expect_age_range")
    if age_range and extracted_age is not None:
        if not (age_range[0] <= int(extracted_age) <= age_range[1]):
            failures.append(
                f"Age: expected {age_range[0]}–{age_range[1]}, got {extracted_age}"
            )

    passed = (category_ok and price_ok and min_results_ok and len(failures) == 0)

    return ScenarioResult(
        scenario_id=scenario["id"],
        passed=passed,
        category_ok=category_ok,
        price_ok=price_ok,
        min_results_ok=min_results_ok,
        top3_precision=top3_precision,
        extracted_category=extracted_cat,
        extracted_sex=extracted_sex,
        extracted_age=extracted_age,
        extracted_price_max=extracted_pmax,
        num_products=len(products),
        elapsed_ms=elapsed,
        failures=failures,
    )


def run_eval(endpoint: str = "http://127.0.0.1:5001", verbose: bool = False):
    print(f"\n{'='*60}")
    print(f"  Vlad Eval — B1.1 Cenários Predefinidos")
    print(f"  Endpoint : {endpoint}")
    print(f"  Cenários : {len(SCENARIOS)}")
    print(f"{'='*60}\n")

    results: list[ScenarioResult] = []
    for sc in SCENARIOS:
        print(f"  [{sc['id']}] ... ", end="", flush=True)
        r = evaluate_scenario(sc, endpoint, verbose)
        results.append(r)
        status = "PASS" if r.passed else "FAIL"
        print(f"{status} ({r.elapsed_ms:.0f}ms, {r.num_products} produtos)")
        if not r.passed and r.failures:
            for f in r.failures:
                print(f"      ✗ {f}")

    # ── Métricas agregadas ────────────────────────────────────────
    n = len(results)
    pass_rate      = sum(r.passed for r in results) / n
    cat_accuracy   = sum(r.category_ok for r in results) / n
    price_ok_rate  = sum(r.price_ok for r in results) / n
    min_res_rate   = sum(r.min_results_ok for r in results) / n
    top3_prec_avg  = sum(r.top3_precision for r in results) / n
    avg_latency    = sum(r.elapsed_ms for r in results) / n

    # Price only for scenarios with budget
    budget_scenarios = [r for r, sc in zip(results, SCENARIOS) if sc.get("expect_price_max")]
    price_compliance = (
        sum(r.price_ok for r in budget_scenarios) / len(budget_scenarios)
        if budget_scenarios else 1.0
    )

    print(f"\n{'─'*60}")
    print(f"  RESULTADOS")
    print(f"{'─'*60}")
    print(f"  Scenario Pass Rate    : {pass_rate*100:.1f}%  (meta: >85%)")
    print(f"  Category Accuracy     : {cat_accuracy*100:.1f}%  (meta: >90%)")
    print(f"  Price Compliance      : {price_compliance*100:.1f}%  (meta: >95%)")
    print(f"  Top-3 Precision       : {top3_prec_avg*100:.1f}%  (meta: >70%)")
    print(f"  Min Results Met       : {min_res_rate*100:.1f}%  (meta: >95%)")
    print(f"  Latência média        : {avg_latency:.0f}ms")
    print(f"{'─'*60}")

    passed_count = sum(r.passed for r in results)
    print(f"\n  {passed_count}/{n} cenários passaram\n")

    return {
        "pass_rate":        round(pass_rate, 3),
        "category_accuracy": round(cat_accuracy, 3),
        "price_compliance": round(price_compliance, 3),
        "top3_precision":   round(top3_prec_avg, 3),
        "min_results_rate": round(min_res_rate, 3),
        "avg_latency_ms":   round(avg_latency, 1),
        "results":          [vars(r) for r in results],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Vlad B1.1 — Avaliação de cenários")
    parser.add_argument("--endpoint", default="http://127.0.0.1:5001")
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args()

    metrics = run_eval(args.endpoint, args.verbose)

    if args.json:
        print(json.dumps(metrics, indent=2, ensure_ascii=False))
