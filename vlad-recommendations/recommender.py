"""
Recommendation engine with two strategies:
  1. Cold-start: demographics-based text search + filters (no prior clicks)
  2. Similar items: vector nearest-neighbor via multi_search (after a click)

Every operation is timed in milliseconds.
"""

import time
import typesense
from demographics import get_demographic_profile


def _ms(t0: float) -> float:
    """Elapsed milliseconds since t0, rounded to 2 decimal places."""
    return round((time.perf_counter() - t0) * 1000, 2)


# ── Blocked categories (adult/inappropriate content) ─────────────
BLOCKED_CATEGORIES = [
    "Sexual Wellness Products",
    "Sexual Wellness Toy Accessories",
    "Adult Toys & Games",
]

SAFE_FILTER = " && ".join(
    f"category_name:!=`{c}`" for c in BLOCKED_CATEGORIES
)


class Recommender:
    def __init__(self, client: typesense.Client, collection: str):
        self.client = client
        self.col = collection
        self._docs = client.collections[collection].documents

    @staticmethod
    def _add_safe_filter(filter_by: str) -> str:
        """Append the adult-content block filter to any existing filter."""
        if filter_by:
            return f"{filter_by} && {SAFE_FILTER}"
        return SAFE_FILTER

    # ──────────────────────────────────────────────────────────────────
    # 1. COLD-START  (demographics → recommendations)
    #    Uses text search + category/price filters + popularity sort.
    # ──────────────────────────────────────────────────────────────────
    def cold_start(self, age: int, sex: str, region: str, k: int = 12) -> dict:
        timings = {}
        t_total = time.perf_counter()

        # Step 1: Build demographic profile
        t0 = time.perf_counter()
        profile = get_demographic_profile(age, sex, region)
        timings["profile_build_ms"] = _ms(t0)

        # Step 2: Text search with demographic category filters
        t0 = time.perf_counter()

        cat_filter = " || ".join(
            f"category_name:=`{c}`" for c in profile["categories"]
        )
        filter_parts = [f"({cat_filter})"]
        if profile["price_max"]:
            filter_parts.append(f"effective_price:<={profile['price_max']}")

        search_params = {
            "q": profile["search_query"],
            "query_by": "title,category_name",
            "filter_by": self._add_safe_filter(" && ".join(filter_parts)),
            "per_page": k,
            "sort_by": "boughtInLastMonth:desc,stars:desc,reviews:desc",
            "exclude_fields": "embedding",
        }

        result = self._docs.search(search_params)
        timings["typesense_search_ms"] = _ms(t0)

        # Fallback 1: remove price cap
        if len(result.get("hits", [])) < max(3, k // 3):
            t0 = time.perf_counter()
            search_params["filter_by"] = self._add_safe_filter(f"({cat_filter})")
            result = self._docs.search(search_params)
            timings["fallback_no_price_ms"] = _ms(t0)

        # Fallback 2: wildcard query, keep category filter
        if len(result.get("hits", [])) < max(3, k // 3):
            t0 = time.perf_counter()
            search_params["q"] = "*"
            result = self._docs.search(search_params)
            timings["fallback_wildcard_ms"] = _ms(t0)

        # Fallback 3: no filters at all (still blocks adult content)
        if len(result.get("hits", [])) < max(3, k // 3):
            t0 = time.perf_counter()
            search_params["filter_by"] = SAFE_FILTER
            result = self._docs.search(search_params)
            timings["fallback_open_ms"] = _ms(t0)

        timings["total_ms"] = _ms(t_total)

        hits = result.get("hits", [])
        products = []
        for h in hits:
            doc = h["document"]
            doc.pop("embedding", None)
            products.append({
                "product": doc,
                "text_match": h.get("text_match"),
                "text_match_info": h.get("text_match_info"),
            })

        return {
            "strategy": "cold_start",
            "profile": {
                "age": age,
                "sex": sex,
                "region": region,
                "top_categories": profile["categories"],
                "price_range": [profile["price_min"], profile["price_max"]],
            },
            "products": products,
            "found": result.get("found", 0),
            "timings": timings,
        }

    # ──────────────────────────────────────────────────────────────────
    # 2. SIMILAR ITEMS  (item click → vector nearest neighbors)
    #    Uses multi_search to handle large embedding payloads via POST.
    # ──────────────────────────────────────────────────────────────────
    def similar_items(self, item_id: str, k: int = 12) -> dict:
        timings = {}
        t_total = time.perf_counter()

        # Step 1: Fetch source item (with embedding)
        t0 = time.perf_counter()
        source = self._docs[item_id].retrieve()
        timings["fetch_source_ms"] = _ms(t0)

        embedding = source.get("embedding", [])
        if not embedding:
            return {
                "strategy": "similar_items",
                "error": "Source item has no embedding",
                "timings": {"fetch_source_ms": timings["fetch_source_ms"]},
            }

        # Step 2: Vector nearest-neighbor via multi_search (POST, no URL length limit)
        t0 = time.perf_counter()
        emb_str = ",".join(map(str, embedding))

        multi_result = self.client.multi_search.perform(
            {
                "searches": [{
                    "collection": self.col,
                    "q": "*",
                    "vector_query": f"embedding:([{emb_str}], k:{k + 1})",
                    "filter_by": self._add_safe_filter(f"id:!={item_id}"),
                    "per_page": k,
                    "exclude_fields": "embedding",
                }]
            },
            {},
        )
        result = multi_result["results"][0]
        timings["vector_search_ms"] = _ms(t0)
        timings["total_ms"] = _ms(t_total)

        # Clean source doc for response
        source.pop("embedding", None)

        hits = result.get("hits", [])
        products = []
        for h in hits:
            doc = h["document"]
            doc.pop("embedding", None)
            products.append({
                "product": doc,
                "vector_distance": h.get("vector_distance"),
            })

        return {
            "strategy": "similar_items",
            "source": source,
            "products": products,
            "found": result.get("found", 0),
            "timings": timings,
        }

    # ──────────────────────────────────────────────────────────────────
    # 3. SEARCH  (general product search with timing)
    # ──────────────────────────────────────────────────────────────────
    def search(self, q: str, page: int = 1, per_page: int = 24) -> dict:
        timings = {}
        t0 = time.perf_counter()

        q = q or "*"
        params = {
            "q": q,
            "query_by": "title,category_name",
            "filter_by": SAFE_FILTER,
            "page": page,
            "per_page": per_page,
            "prefix": "true,true",
            "exclude_fields": "embedding",
        }
        if q == "*":
            params["sort_by"] = "boughtInLastMonth:desc,stars:desc,reviews:desc"

        result = self._docs.search(params)
        timings["search_ms"] = _ms(t0)

        hits = result.get("hits", [])
        products = [h["document"] for h in hits]

        return {
            "products": products,
            "found": result.get("found", 0),
            "page": page,
            "per_page": per_page,
            "timings": timings,
        }

    # ──────────────────────────────────────────────────────────────────
    # 4. GET PRODUCT  (single product detail)
    # ──────────────────────────────────────────────────────────────────
    def get_product(self, item_id: str) -> dict:
        t0 = time.perf_counter()
        doc = self._docs[item_id].retrieve()
        doc.pop("embedding", None)
        return {
            "product": doc,
            "timings": {"fetch_ms": _ms(t0)},
        }
