"""
Data store: loads crm-products.jsonl into memory and exposes
fast search / lookup methods used by the recommendation engine.
"""

import json
import os
import time
import random
import re
import unicodedata

# ── Path to the JSONL file ────────────────────────────────────────
_DEFAULT_PATH = os.path.join(
    os.path.dirname(__file__),
    "crm-products.jsonl.crdownload",
)

# ── Stopwords (ignored when scoring similarity) ───────────────────
_STOPWORDS = frozenset(
    "de da do das dos com para em no na nos nas por um uma e a o os as "
    "kit set c/ c pack pç pc peça unid und".split()
)


# ── Accent-insensitive normalisation ─────────────────────────────
def _strip_accents(text: str) -> str:
    """Remove accents: rosé→rose, calção→calcao, café→cafe."""
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def _normalise_text(text: str) -> str:
    """Lowercase + strip accents for search comparison."""
    return _strip_accents(text.lower())


def _title_tokens(title: str) -> set[str]:
    """Extract meaningful keyword tokens from a product title."""
    norm = _normalise_text(title)
    raw = re.findall(r"[a-z0-9]+", norm)
    return {w for w in raw if len(w) > 2 and w not in _STOPWORDS}


# ── Product normalisation ─────────────────────────────────────────
def _normalize(raw: dict) -> dict:
    offer     = raw.get("offer") or {}
    thumbnail = raw.get("thumbnail") or {}
    images    = raw.get("images") or []
    rating    = raw.get("rating") or {}
    prod_info = raw.get("product") or {}

    img_url = thumbnail.get("default") or (images[0] if images else "")
    title   = raw.get("name", "")

    cat      = raw.get("category", "")
    subcat   = raw.get("subCategory", "")
    brand    = prod_info.get("brand", "")
    dept     = raw.get("department", "")

    # Pre-build normalised search text (no accents, lowercase)
    search_text = _normalise_text(
        f"{title} {cat} {subcat} {brand} {dept}"
    )

    return {
        "id":              raw.get("id") or raw.get("skuId", ""),
        "title":           title,
        "imgUrl":          img_url,
        "effective_price": offer.get("price"),
        "original_price":  offer.get("originalPrice"),
        "stars":           float(rating.get("avg") or 0),
        "reviews":         int(rating.get("reviews") or 0),
        "category_name":   cat,
        "department":      dept,
        "sub_category":    subcat,
        "brand":           brand,
        "slug":            raw.get("slug", ""),
        "productURL":      "/" + raw.get("slug", ""),
        "is_available":    bool(offer.get("isAvailable", False)),
        "stock":           ((offer.get("stocks") or {})
                            .get("default", {}).get("balance", 0)),
        "_tokens":         _title_tokens(title),
        "_search":         search_text,
    }


# ── DataStore ─────────────────────────────────────────────────────
class DataStore:
    def __init__(self, path: str = _DEFAULT_PATH):
        t0 = time.perf_counter()
        self._all: list[dict]           = []
        self._by_id: dict[str, dict]    = {}
        self._by_cat: dict[str, list]   = {}
        self._by_subcat: dict[str, list] = {}
        self._by_brand: dict[str, list] = {}
        self._by_dept: dict[str, list]  = {}
        self._tokens: dict[str, set]    = {}   # id → title tokens
        self._search: dict[str, str]    = {}   # id → normalised search text

        self._load(path)

        elapsed = round((time.perf_counter() - t0) * 1000)
        print(f"[DataStore] Loaded {len(self._all):,} products in {elapsed} ms")

    # ── Loading ───────────────────────────────────────────────────
    def _load(self, path: str):
        with open(path, "rb") as fh:
            for raw_line in fh:
                raw_line = raw_line.strip()
                if not raw_line:
                    continue
                # Per-line encoding: try UTF-8 first, fallback to Latin-1
                try:
                    line = raw_line.decode("utf-8")
                except UnicodeDecodeError:
                    line = raw_line.decode("latin-1")
                try:
                    raw = json.loads(line)
                except json.JSONDecodeError:
                    continue

                p = _normalize(raw)
                if not p["id"]:
                    continue

                tokens      = p.pop("_tokens")
                search_text = p.pop("_search")

                self._all.append(p)
                self._by_id[p["id"]]    = p
                self._tokens[p["id"]]   = tokens
                self._search[p["id"]]   = search_text

                cat = p["category_name"]
                self._by_cat.setdefault(cat, []).append(p)

                subcat = p["sub_category"]
                if subcat:
                    self._by_subcat.setdefault(subcat, []).append(p)

                brand = p["brand"]
                if brand:
                    self._by_brand.setdefault(brand, []).append(p)

                dept = p["department"]
                if dept:
                    self._by_dept.setdefault(dept, []).append(p)

    # ── Properties ────────────────────────────────────────────────
    @property
    def total(self) -> int:
        return len(self._all)

    @property
    def categories(self) -> list[str]:
        return sorted(self._by_cat.keys())

    def categories_with_counts(self, top_n: int = 20) -> list[dict]:
        """Return top N categories sorted by product count."""
        items = [(cat, len(prods)) for cat, prods in self._by_cat.items()]
        items.sort(key=lambda x: -x[1])
        return [{"name": c, "count": n} for c, n in items[:top_n]]

    # ── Get by exact category ─────────────────────────────────────
    def get_by_category(self, category: str, page: int = 1,
                        per_page: int = 60) -> dict:
        t0   = time.perf_counter()
        pool = self._by_cat.get(category, [])
        found  = len(pool)
        start  = (page - 1) * per_page
        results = pool[start : start + per_page]
        return {
            "products": results,
            "found":    found,
            "category": category,
            "page":     page,
            "per_page": per_page,
            "timings":  {"search_ms": round((time.perf_counter() - t0) * 1000, 2)},
        }

    # ── Lookup ────────────────────────────────────────────────────
    def get_by_id(self, product_id: str) -> dict | None:
        return self._by_id.get(product_id)

    # ── Search with relevance scoring (OR logic) ──────────────────
    _SEARCH_STOP = frozenset(
        "de da do das dos com para em no na nos nas por um uma uns umas "
        "e a o os as ao aos que se seu sua meu minha meus minhas "
        "quero gostaria preciso procuro busco estou ate reais anos "
        "quer voce ele ela isso essa esse ter ser "
        "algo alguma algum outras outros outro outra qualquer nenhum "
        "produto item coisa coisas varios varias todos toda tudo "
        "bom boa bons boas otimo otima melhor maior menor mais menos "
        "novo nova novos novas igual tipo como qual quais quanto quantos".split()
    )

    def search(self, q: str = "", page: int = 1,
               per_page: int = 24) -> dict:
        t0 = time.perf_counter()
        q_norm = _normalise_text((q or "").strip())
        # Extract only alphanumeric tokens (strips punctuation like !, ?, etc.)
        all_tokens = re.findall(r"[a-z0-9]+", q_norm)
        # Remove stopwords and very short tokens
        tokens = [t for t in all_tokens if t not in self._SEARCH_STOP and len(t) > 1]
        if not tokens:
            tokens = [t for t in all_tokens if len(t) > 1]

        if not tokens:
            pool = [(0, p) for p in self._all]
        else:
            num_tokens = len(tokens)

            pool = []
            for p in self._all:
                haystack = self._search.get(p["id"], "")
                title_norm = _normalise_text(p["title"] or "")
                subcat_norm = _normalise_text(p["sub_category"] or "")
                cat_norm = _normalise_text(p["category_name"] or "")

                matched = 0
                score = 0.0

                for tok in tokens:
                    in_title   = tok in title_norm
                    in_subcat  = tok in subcat_norm
                    in_cat     = tok in cat_norm
                    in_any     = tok in haystack

                    if not in_any:
                        continue

                    matched += 1

                    if re.search(r'\b' + re.escape(tok) + r'\b', title_norm):
                        score += 10
                        # Position bonus: keyword at START of title = primary subject
                        # "Boneca Milk Babys" scores higher than "Calcinha AF Boneca"
                        title_words = re.findall(r'[a-z0-9]+', title_norm)
                        if title_words and title_words[0] == tok:
                            score += 10  # first word = the product IS this thing
                        elif title_words and len(title_words) > 1 and title_words[1] == tok:
                            score += 5   # second word = still a primary descriptor
                    elif in_title:
                        score += 5
                    elif in_subcat:
                        score += 7
                    elif in_cat:
                        score += 3
                    else:
                        score += 1

                # Must match at least 1 token
                if matched == 0:
                    continue

                # Big bonus for all tokens matched
                if matched == num_tokens and num_tokens > 1:
                    score += 20
                # Partial match bonus (proportional)
                elif matched > 1:
                    score += (matched / num_tokens) * 10

                if p["is_available"]:
                    score += 1
                if p["stars"] and p["stars"] >= 4.0:
                    score += 1

                pool.append((score, p))

            pool.sort(key=lambda x: -x[0])

        found   = len(pool)
        start   = (page - 1) * per_page
        results = [p for _, p in pool[start : start + per_page]]

        return {
            "products": results,
            "found":    found,
            "page":     page,
            "per_page": per_page,
            "timings":  {"search_ms": round((time.perf_counter() - t0) * 1000, 2)},
        }

    # ── Sex-based product filter ──────────────────────────────────
    _F_TOKENS = frozenset([
        "feminino", "feminina", "femininos", "femininas",
        "mulher", "mulheres", "dama", "damas", "ladies",
        "ela", "feminil",
        # Presentes tipicamente femininos
        "buque", "bouquet", "rosas",
    ])
    _M_TOKENS = frozenset([
        "masculino", "masculina", "masculinos", "masculinas",
        "homem", "homens", "senhor", "masc",
    ])

    # Categories that default to male — products without explicit female
    # markers are filtered out for female cold-start profiles
    _MALE_DEFAULT_CATS = frozenset(["Camisetas", "Camisas", "Masculino"])

    # Tokens that explicitly mark a product as female-appropriate
    _F_OK_TOKENS = frozenset([
        "feminino", "feminina", "femininos", "femininas",
        "unissex", "unisex", "mulher", "dama",
    ])

    def _wrong_sex_for(self, product: dict, sex: str) -> bool:
        """Returns True if product should be excluded for this sex profile."""
        title   = product.get("title", "")
        subcat  = product.get("sub_category", "")
        cat     = product.get("category_name", "")
        text    = _normalise_text(f"{title} {subcat}")
        tokens  = set(re.findall(r"[a-z]+", text))

        if sex == "M" and tokens & self._F_TOKENS:
            return True

        if sex == "F":
            # Explicit male indicator
            if tokens & self._M_TOKENS:
                return True
            # Male-default categories: require explicit female marker
            if cat in self._MALE_DEFAULT_CATS:
                if not (tokens & self._F_OK_TOKENS):
                    return True

        return False

    # ── By categories (for cold-start) ────────────────────────────
    # Tokens that indicate a product is for babies/children — filtered for adults
    _CHILD_TITLE_TOKENS = frozenset([
        "bebe", "recem", "nascido", "newborn",
        "infantil",   # "Tênis Infantil" — adults don't wear this
        "menino", "menina",  # e.g. "Tênis Bebê Kurz Menino"
    ])

    def get_by_categories(self, categories: list[str], k: int = 20,
                           price_max: float | None = None,
                           sex: str = "", age: int = 25) -> list[dict]:
        """
        Returns k products ensuring representation from each category.
        Per-category best-rated products are selected, then shuffled for
        freshness. This prevents a single high-rated category from dominating.
        """
        if not categories:
            return []

        per_cat = max(3, (k * 2) // len(categories))

        collected: list[dict] = []
        for cat in categories:
            cat_pool = self._by_cat.get(cat, [])

            # Apply price filter per category
            if price_max:
                filtered = [p for p in cat_pool
                            if p["effective_price"] is not None
                            and p["effective_price"] <= price_max]
                if len(filtered) >= 2:
                    cat_pool = filtered

            # Filter out products for the opposite sex
            if sex:
                gender_ok = [p for p in cat_pool if not self._wrong_sex_for(p, sex)]
                if len(gender_ok) >= max(2, per_cat // 2):
                    cat_pool = gender_ok

            # Filter child/baby title keywords for adult users (age >= 18)
            # Always apply — empty results just skip that category in round-robin
            if age >= 18:
                cat_pool = [
                    p for p in cat_pool
                    if not (set(re.findall(r"[a-z]+", _normalise_text(p.get("title", ""))))
                            & self._CHILD_TITLE_TOKENS)
                ]

            # Take best-rated available products from this category
            cat_sorted = sorted(
                cat_pool,
                key=lambda p: (
                    not p["is_available"],
                    -(p["stars"] or 0),
                    -(p["reviews"] or 0),
                ),
            )
            collected.extend(cat_sorted[:per_cat])

        if len(collected) < k:
            # Fallback: add more from the pool without price filter
            seen = {p["id"] for p in collected}
            for cat in categories:
                for p in self._by_cat.get(cat, []):
                    if p["id"] not in seen:
                        collected.append(p)
                        seen.add(p["id"])
                        if len(collected) >= k * 2:
                            break

        # Group by category maintaining per-category sort order
        by_cat: dict[str, list[dict]] = {}
        for p in collected:
            by_cat.setdefault(p["category_name"], []).append(p)

        # Round-robin interleave: 1 from each category, then 2nd from each, etc.
        # This guarantees every category in `categories` appears in the output
        cat_iters = [iter(by_cat.get(c, [])) for c in categories if c in by_cat]
        seen_ids: set[str] = set()
        result: list[dict] = []
        while len(result) < k:
            added_any = False
            for it in cat_iters:
                try:
                    p = next(it)
                    if p["id"] not in seen_ids:
                        seen_ids.add(p["id"])
                        result.append(p)
                        added_any = True
                        if len(result) >= k:
                            break
                except StopIteration:
                    pass
            if not added_any:
                break

        return result

    # ── Similar items ─────────────────────────────────────────────
    def get_similar(self, product_id: str, k: int = 8) -> list[dict]:
        """
        Find products similar to the given one using a multi-signal
        scoring approach:
          +5  same sub_category
          +3  same brand
          +2  same category
          +1  same department
          +1  per shared title keyword (capped at 5)
        Returns the top-k scored items.
        """
        source = self._by_id.get(product_id)
        if not source:
            return []

        src_cat    = source["category_name"]
        src_subcat = source["sub_category"]
        src_brand  = source["brand"]
        src_dept   = source["department"]
        src_tokens = self._tokens.get(product_id, set())

        # Build a candidate pool — capped at 300 to keep scoring O(1)
        # Priority: subcat > brand > category (best-rated first per source)
        _CAP = 300
        seen = {product_id}
        candidates: dict[str, dict] = {}

        def _add(items: list[dict], limit: int = _CAP):
            for p in items:
                if len(candidates) >= limit:
                    break
                pid = p["id"]
                if pid not in seen:
                    seen.add(pid)
                    candidates[pid] = p

        if src_subcat:
            _add(self._by_subcat.get(src_subcat, []), 100)
        if src_brand:
            _add(self._by_brand.get(src_brand, []), 150)
        _add(self._by_cat.get(src_cat, []), _CAP)
        if src_dept and len(candidates) < _CAP:
            _add(self._by_dept.get(src_dept, []), _CAP)

        # Score each candidate
        scored: list[tuple[float, dict]] = []
        for p in candidates.values():
            score = 0.0
            if p["sub_category"] and p["sub_category"] == src_subcat:
                score += 5
            if p["brand"] and p["brand"] == src_brand:
                score += 3
            if p["category_name"] == src_cat:
                score += 2
            if p["department"] == src_dept:
                score += 1

            # Title keyword overlap
            overlap = len(src_tokens & self._tokens.get(p["id"], set()))
            score += min(overlap, 5)

            # Small bonus for similar price range
            src_price = source["effective_price"] or 0
            p_price   = p["effective_price"] or 0
            if src_price > 0 and p_price > 0:
                ratio = min(src_price, p_price) / max(src_price, p_price)
                score += ratio  # 0..1 bonus

            scored.append((score, p))

        # Sort by score descending
        scored.sort(key=lambda x: -x[0])

        # MMR selection for diversity across sub-categories
        lambda_mmr = 0.7
        max_score = scored[0][0] if scored else 1.0

        selected: list[dict] = []
        remaining = list(scored)
        seen_titles: set[str] = set()
        results: list[dict] = []

        while remaining and len(results) < k:
            best_idx = -1
            best_mmr = float("-inf")

            for i, (score, p) in enumerate(remaining):
                # Diversity penalty: fraction of already-selected items
                # sharing the same sub_category, capped at 1.0
                p_subcat = p["sub_category"]
                same_subcat_count = sum(
                    1 for s in selected
                    if s["sub_category"] == p_subcat
                ) if p_subcat else 0
                denom = max(len(selected), 1)
                same_subcat_penalty = min(same_subcat_count / denom, 1.0)

                mmr_score = (
                    lambda_mmr * (score / max_score)
                    - (1 - lambda_mmr) * same_subcat_penalty
                )

                if mmr_score > best_mmr:
                    best_mmr = mmr_score
                    best_idx = i

            if best_idx == -1:
                break

            _, best_p = remaining.pop(best_idx)
            title_key = best_p["title"].strip().lower()
            if title_key in seen_titles:
                continue
            seen_titles.add(title_key)
            selected.append(best_p)
            results.append(best_p)

        return results


# ── Singleton ─────────────────────────────────────────────────────
_store: DataStore | None = None


def get_store() -> DataStore:
    global _store
    if _store is None:
        _store = DataStore()
    return _store
