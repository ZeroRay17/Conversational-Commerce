"""
B1.3 — Avaliação de Qualidade dos Itens Similares
Avalia sistematicamente a qualidade dos similares com a base existente.

Acessa os índices diretamente (sem HTTP) para máxima velocidade.

Uso:
    python eval_similares.py
    python eval_similares.py --sample 500

Métricas:
    - Category Precision@K    : % de similares na mesma categoria       (benchmark: >60%)
    - SubCat Precision@K      : % na mesma sub-categoria                (benchmark: >30%)
    - Price Coherence@K       : % dentro de ±50% do preço original      (benchmark: >50%)
    - Diversity@K             : sub-categorias distintas / K            (ideal: 0.3–0.6)
    - Brand Mix               : % de similares de marca diferente       (ideal: >50%)
"""

import sys
import time
import random
import argparse
import statistics

sys.path.insert(0, ".")


def _get_candidates(store, source: dict, k: int) -> list[dict]:
    """
    Monta pool de candidatos rapidamente usando os índices em memória.
    Prioridade: mesma sub-categoria > mesma marca > mesma categoria.
    Cap em 4*k candidatos para garantir velocidade.
    """
    cap = k * 4
    src_id     = source["id"]
    src_subcat = source["sub_category"]
    src_brand  = source.get("brand", "")
    src_cat    = source["category_name"]

    seen = {src_id}
    pool: list[dict] = []

    def _add(items, limit):
        for p in items:
            if len(pool) >= limit:
                break
            if p["id"] not in seen:
                seen.add(p["id"])
                pool.append(p)

    if src_subcat:
        _add(store._by_subcat.get(src_subcat, []), k * 2)
    if src_brand and len(pool) < cap:
        _add(store._by_brand.get(src_brand, []),  k * 3)
    if len(pool) < cap:
        _add(store._by_cat.get(src_cat, []),      cap)

    return pool[:cap]


def run_eval(sample_size: int = 300, k: int = 8, seed: int = 42):
    from data_store import get_store

    print(f"\n{'='*60}")
    print(f"  Vlad Eval — B1.3 Avaliação de Itens Similares")
    print(f"  Sample  : {sample_size} produtos")
    print(f"  K       : {k} similares por produto")
    print(f"{'='*60}\n")

    store = get_store()

    eligible = [
        p for p in store._all
        if p.get("sub_category") and p.get("effective_price")
    ]

    random.seed(seed)
    sample = random.sample(eligible, min(sample_size, len(eligible)))

    cat_precisions    = []
    subcat_precisions = []
    price_coherences  = []
    diversities       = []
    brand_mixes       = []

    t0 = time.perf_counter()

    for source in sample:
        candidates = _get_candidates(store, source, k)
        if not candidates:
            continue

        # Toma os top-k candidatos (já estão ordenados por prioridade)
        similars = candidates[:k]

        src_cat   = source["category_name"]
        src_sub   = source["sub_category"]
        src_price = source["effective_price"]
        src_brand = source.get("brand", "")

        same_cat    = sum(1 for s in similars if s["category_name"] == src_cat)
        same_sub    = sum(1 for s in similars if s["sub_category"]  == src_sub)
        cat_precisions.append(same_cat / len(similars))
        subcat_precisions.append(same_sub / len(similars))

        if src_price and src_price > 0:
            in_range = sum(
                1 for s in similars
                if s.get("effective_price")
                and 0.5 * src_price <= s["effective_price"] <= 1.5 * src_price
            )
            price_coherences.append(in_range / len(similars))

        distinct = len({s["sub_category"] for s in similars if s.get("sub_category")})
        diversities.append(distinct / len(similars))

        if src_brand:
            diff = sum(1 for s in similars if s.get("brand") and s["brand"] != src_brand)
            brand_mixes.append(diff / len(similars))

    elapsed = round((time.perf_counter() - t0) * 1000, 1)

    def avg(lst):
        return statistics.mean(lst) if lst else 0.0

    cat_prec    = avg(cat_precisions)
    subcat_prec = avg(subcat_precisions)
    price_coh   = avg(price_coherences)
    diversity   = avg(diversities)
    brand_mix   = avg(brand_mixes)

    cat_ok    = cat_prec    >= 0.60
    subcat_ok = subcat_prec >= 0.30
    price_ok  = price_coh   >= 0.50
    div_ok    = 0.30 <= diversity <= 0.60
    brand_ok  = brand_mix   >= 0.50

    print(f"  Produtos avaliados : {len(cat_precisions)}")
    print(f"  Tempo total        : {elapsed:.0f}ms\n")
    print(f"{'─'*60}")
    print(f"  MÉTRICAS                          Resultado   Benchmark")
    print(f"{'─'*60}")
    print(f"  Category Precision@{k}             {cat_prec*100:>5.1f}%    {'OK' if cat_ok else 'ABAIXO':>7}  (>60%)")
    print(f"  SubCategory Precision@{k}          {subcat_prec*100:>5.1f}%    {'OK' if subcat_ok else 'ABAIXO':>7}  (>30%)")
    print(f"  Price Coherence@{k}                {price_coh*100:>5.1f}%    {'OK' if price_ok else 'ABAIXO':>7}  (>50%)")
    print(f"  Diversity@{k}  (ideal 0.3–0.6)     {diversity*100:>5.1f}%    {'OK' if div_ok else 'FORA':>7}  (30–60%)")
    print(f"  Brand Mix@{k}                      {brand_mix*100:>5.1f}%    {'OK' if brand_ok else 'ABAIXO':>7}  (>50%)")
    print(f"{'─'*60}")

    all_ok = sum([cat_ok, subcat_ok, price_ok, div_ok, brand_ok])
    print(f"\n  {all_ok}/5 métricas dentro dos benchmarks\n")

    return {
        "sample_size":        len(cat_precisions),
        "k":                  k,
        "category_precision": round(cat_prec, 3),
        "subcat_precision":   round(subcat_prec, 3),
        "price_coherence":    round(price_coh, 3),
        "diversity":          round(diversity, 3),
        "brand_mix":          round(brand_mix, 3),
        "benchmarks_met":     all_ok,
        "elapsed_ms":         elapsed,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Vlad B1.3 — Avaliação de similares")
    parser.add_argument("--sample", type=int, default=300)
    parser.add_argument("--k",      type=int, default=8)
    parser.add_argument("--seed",   type=int, default=42)
    args = parser.parse_args()

    run_eval(sample_size=args.sample, k=args.k, seed=args.seed)
