"""
Inverted index for fast full-text search over the product catalog.

Replaces the O(n) linear scan in data_store.search() with an O(k) token
lookup where k is the number of matching documents.

Design:
- Token -> set of product ids (posting lists)
- Documents scored with a simplified BM25 variant
- Field boosting: title >> subcategory > category > brand > department
- Zero external dependencies

Performance target:
    - Build: ~2-4 seconds for 70k products (one-time, at startup)
    - Query: <10 ms p50, <30 ms p99 (was 200-400 ms with linear scan)

Memory cost: ~50-80 MB for 70k products (acceptable for our use case).
"""

from __future__ import annotations

import math
import re
import time
from collections import defaultdict
from typing import Any

from utils import normalize_text, SEARCH_STOPWORDS


# ═══════════════════════════════════════════════════════════════════
#  Field weights (tuned for BR e-commerce relevance)
# ═══════════════════════════════════════════════════════════════════

FIELD_WEIGHTS = {
    "title": 5.0,
    "subcat": 3.0,
    "category": 2.0,
    "brand": 1.5,
    "dept": 1.0,
}

# BM25 parameters
BM25_K1 = 1.5
BM25_B = 0.75


# ═══════════════════════════════════════════════════════════════════
#  InvertedIndex
# ═══════════════════════════════════════════════════════════════════


def _tokenize(text: str) -> list[str]:
    """Normalize and tokenize a field."""
    return [
        t for t in re.findall(r"[a-z0-9]+", normalize_text(text or ""))
        if len(t) >= 2 and t not in SEARCH_STOPWORDS
    ]


class InvertedIndex:
    """
    Token -> posting list inverted index with BM25 scoring.

    Usage:
        idx = InvertedIndex()
        idx.build(products)   # O(n) once at startup
        hits = idx.search("vinho italiano", top_k=30)
    """

    __slots__ = (
        "_postings", "_doc_lengths", "_avg_length",
        "_title_positions", "_product_refs", "_num_docs", "_build_ms",
    )

    def __init__(self) -> None:
        # token -> {doc_id: weighted_term_freq}
        self._postings: dict[str, dict[str, float]] = defaultdict(dict)
        # doc_id -> weighted document length (for BM25 normalization)
        self._doc_lengths: dict[str, float] = {}
        # doc_id -> position of tokens in title (for exact match boost)
        self._title_positions: dict[str, list[str]] = {}
        # doc_id -> original product dict reference
        self._product_refs: dict[str, dict] = {}
        self._avg_length: float = 0.0
        self._num_docs: int = 0
        self._build_ms: float = 0.0

    # ── Build ─────────────────────────────────────────────────────

    def build(self, products: list[dict]) -> None:
        """Build the index from a list of product dicts. O(n*m) where m = avg tokens."""
        t0 = time.perf_counter()
        self._postings.clear()
        self._doc_lengths.clear()
        self._title_positions.clear()
        self._product_refs.clear()

        total_length = 0.0
        for p in products:
            pid = p.get("id")
            if not pid:
                continue
            self._product_refs[pid] = p

            title_tokens = _tokenize(p.get("title", ""))
            subcat_tokens = _tokenize(p.get("sub_category", ""))
            cat_tokens = _tokenize(p.get("category_name", ""))
            brand_tokens = _tokenize(p.get("brand", ""))
            dept_tokens = _tokenize(p.get("department", ""))

            self._title_positions[pid] = title_tokens

            doc_length = 0.0

            for token in title_tokens:
                self._postings[token][pid] = (
                    self._postings[token].get(pid, 0.0) + FIELD_WEIGHTS["title"]
                )
                doc_length += FIELD_WEIGHTS["title"]
            for token in subcat_tokens:
                self._postings[token][pid] = (
                    self._postings[token].get(pid, 0.0) + FIELD_WEIGHTS["subcat"]
                )
                doc_length += FIELD_WEIGHTS["subcat"]
            for token in cat_tokens:
                self._postings[token][pid] = (
                    self._postings[token].get(pid, 0.0) + FIELD_WEIGHTS["category"]
                )
                doc_length += FIELD_WEIGHTS["category"]
            for token in brand_tokens:
                self._postings[token][pid] = (
                    self._postings[token].get(pid, 0.0) + FIELD_WEIGHTS["brand"]
                )
                doc_length += FIELD_WEIGHTS["brand"]
            for token in dept_tokens:
                self._postings[token][pid] = (
                    self._postings[token].get(pid, 0.0) + FIELD_WEIGHTS["dept"]
                )
                doc_length += FIELD_WEIGHTS["dept"]

            self._doc_lengths[pid] = doc_length
            total_length += doc_length

        self._num_docs = len(self._doc_lengths)
        self._avg_length = total_length / self._num_docs if self._num_docs else 1.0
        self._build_ms = round((time.perf_counter() - t0) * 1000, 1)

    # ── Search ────────────────────────────────────────────────────

    def search(self, query: str, top_k: int = 30) -> list[tuple[float, dict]]:
        """
        BM25-ranked search. Returns list of (score, product_dict) sorted desc.

        Time complexity: O(t * sum(|posting_list_i|)) where t = query tokens.
        In practice this is 100-1000x faster than a linear scan because the
        posting lists are small (few thousand docs max per token).
        """
        q_tokens = _tokenize(query)
        if not q_tokens:
            return []

        # Candidate docs: union of all docs that contain ANY query token
        scores: dict[str, float] = {}
        matched_tokens: dict[str, int] = defaultdict(int)

        for token in q_tokens:
            postings = self._postings.get(token)
            if not postings:
                continue
            # Inverse document frequency
            df = len(postings)
            idf = math.log((self._num_docs - df + 0.5) / (df + 0.5) + 1.0)

            for doc_id, tf in postings.items():
                dl = self._doc_lengths.get(doc_id, self._avg_length)
                norm = 1 - BM25_B + BM25_B * (dl / self._avg_length)
                bm25 = idf * (tf * (BM25_K1 + 1)) / (tf + BM25_K1 * norm)
                scores[doc_id] = scores.get(doc_id, 0.0) + bm25
                matched_tokens[doc_id] += 1

        if not scores:
            return []

        # Boost: docs matching ALL query tokens get a large bonus
        num_tokens = len(q_tokens)
        for doc_id, cnt in matched_tokens.items():
            if cnt == num_tokens and num_tokens > 1:
                scores[doc_id] *= 1.5

        # Boost: exact title prefix matches (first word = query token)
        for doc_id in list(scores.keys()):
            title_toks = self._title_positions.get(doc_id, [])
            if title_toks and title_toks[0] in q_tokens:
                scores[doc_id] *= 1.3

        # Availability and rating boost (cheap post-filter)
        results: list[tuple[float, dict]] = []
        for doc_id, score in scores.items():
            prod = self._product_refs.get(doc_id)
            if not prod:
                continue
            if prod.get("is_available"):
                score *= 1.05
            if (prod.get("stars") or 0) >= 4.0:
                score *= 1.03
            results.append((score, prod))

        # Top-K selection via partial sort (heapq would be O(n log k) but
        # for top_k=30 and n~few thousand the simple sort is fine)
        results.sort(key=lambda x: -x[0])
        return results[:top_k]

    # ── Stats ─────────────────────────────────────────────────────

    def stats(self) -> dict[str, Any]:
        return {
            "num_docs": self._num_docs,
            "num_tokens": len(self._postings),
            "avg_doc_length": round(self._avg_length, 2),
            "build_ms": self._build_ms,
            "memory_bytes_estimate": (
                sum(len(p) * 60 for p in self._postings.values())  # rough
                + len(self._doc_lengths) * 40
            ),
        }
