"""
Recommendation engine backed by in-memory DataStore (JSONL).
Replaces the previous Typesense-based implementation.
"""

import time
from data_store import DataStore
from demographics import get_demographic_profile


def _ms(t0: float) -> float:
    return round((time.perf_counter() - t0) * 1000, 2)


# ── Cohort cache for cold_start ───────────────────────────────────
_cohort_cache: dict = {}
_COHORT_CACHE_MAX = 200


class Recommender:
    def __init__(self, store: DataStore):
        self.store = store

    # ── 1. Cold-Start ─────────────────────────────────────────────
    def cold_start(self, age: int, sex: str, region: str,
                   k: int = 20) -> dict:
        age_bucket = (age // 5) * 5
        cache_key = (age_bucket, sex.upper(), region.upper(), k)

        if cache_key in _cohort_cache:
            cached = _cohort_cache[cache_key]
            cached["timings"]["from_cache"] = True
            return cached

        timings = {}
        t_total = time.perf_counter()

        t0 = time.perf_counter()
        profile = get_demographic_profile(age, sex, region)
        timings["profile_build_ms"] = _ms(t0)

        t0 = time.perf_counter()
        products = self.store.get_by_categories(
            profile["categories"], k=k,
            price_max=profile["price_max"],
            sex=sex,
            age=age,
        )
        timings["search_ms"] = _ms(t0)
        timings["total_ms"]  = _ms(t_total)

        result = {
            "strategy": "cold_start",
            "profile": {
                "age":            age,
                "sex":            sex,
                "region":         region,
                "top_categories": profile["categories"],
                "price_range":    [profile["price_min"], profile["price_max"]],
            },
            "products": [{"product": p} for p in products],
            "found":    len(products),
            "timings":  timings,
        }

        # FIFO eviction if cache is at capacity
        if len(_cohort_cache) >= _COHORT_CACHE_MAX:
            oldest_key = next(iter(_cohort_cache))
            del _cohort_cache[oldest_key]
        _cohort_cache[cache_key] = result

        return result

    # ── 2. Similar Items ──────────────────────────────────────────
    def similar_items(self, item_id: str, k: int = 8) -> dict:
        t_total = time.perf_counter()

        source = self.store.get_by_id(item_id)
        if not source:
            return {
                "strategy": "similar_items",
                "error":    f"Product {item_id!r} not found",
                "timings":  {"total_ms": _ms(t_total)},
            }

        t0       = time.perf_counter()
        products = self.store.get_similar(item_id, k=k)
        search_ms = _ms(t0)

        return {
            "strategy": "similar_items",
            "source":   source,
            "products": [{"product": p} for p in products],
            "found":    len(products),
            "timings":  {"search_ms": search_ms, "total_ms": _ms(t_total)},
        }

    # ── 3. Search ─────────────────────────────────────────────────
    def search(self, q: str, page: int = 1, per_page: int = 24) -> dict:
        return self.store.search(q, page=page, per_page=per_page)

    # ── 4. Get Product ────────────────────────────────────────────
    def get_product(self, item_id: str) -> dict:
        t0  = time.perf_counter()
        doc = self.store.get_by_id(item_id)
        if not doc:
            raise KeyError(f"Product {item_id!r} not found")
        return {
            "product": doc,
            "timings": {"fetch_ms": _ms(t0)},
        }
