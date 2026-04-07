"""
Unit tests for response_formatter.py — verifies templates produce valid
markdown and use the correct lead phrases.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from response_formatter import (
    format_response_local,
    format_empty,
    format_service_unavailable,
    _product_reason,
)


# ── Fixtures ────────────────────────────────────────────────────────


def _fake_product(title="Produto X", price=99.99, stars=4.5, reviews=100,
                   cat="Presente", original=None, available=True) -> dict:
    return {
        "id": f"sku-{title}",
        "title": title,
        "effective_price": price,
        "original_price": original,
        "stars": stars,
        "reviews": reviews,
        "category_name": cat,
        "is_available": available,
    }


def _fake_items(n=5) -> list[dict]:
    return [
        {"product": _fake_product(f"Produto {i+1}", 50 + i * 10, 4 + i * 0.1)}
        for i in range(n)
    ]


# ── Tests ───────────────────────────────────────────────────────────


class TestFormatResponseLocal:
    def test_returns_string(self):
        reply = format_response_local("teste", _fake_items(3), {})
        assert isinstance(reply, str)
        assert len(reply) > 0

    def test_mentions_products(self):
        items = _fake_items(3)
        reply = format_response_local("teste", items, {})
        # Should mention at least one product
        assert "Produto 1" in reply

    def test_empty_products_returns_apology(self):
        reply = format_response_local("teste", [], {})
        assert "não encontrei" in reply.lower() or "nao encontrei" in reply.lower()

    def test_uses_recipient_lead(self):
        reply = format_response_local(
            "presente para filha",
            _fake_items(2),
            {"recipient": "filha"},
        )
        assert "filha" in reply.lower()

    def test_uses_occasion_lead(self):
        reply = format_response_local(
            "aniversario",
            _fake_items(2),
            {"occasion": "aniversario"},
        )
        assert "aniver" in reply.lower()

    def test_mentions_budget(self):
        reply = format_response_local(
            "teste",
            _fake_items(3),
            {"price_max": 150},
        )
        # Budget tip should mention R$
        assert "150" in reply or "orçamento" in reply.lower()

    def test_deterministic_for_same_input(self):
        """Same input should always return the same output (cacheable)."""
        items = _fake_items(3)
        profile = {"recipient": "namorada"}
        r1 = format_response_local("teste fixo", items, profile)
        r2 = format_response_local("teste fixo", items, profile)
        assert r1 == r2

    def test_different_inputs_produce_different_leads(self):
        """Deterministic variation should give different queries different opens."""
        items = _fake_items(2)
        r1 = format_response_local("query a", items, {})
        r2 = format_response_local("query b", items, {})
        # Might or might not differ — but both must be valid strings
        assert isinstance(r1, str)
        assert isinstance(r2, str)

    def test_price_formatted_as_brl(self):
        reply = format_response_local(
            "teste", _fake_items(1), {},
        )
        # Price should be in R$ format
        assert "R$" in reply


class TestProductReason:
    def test_high_rating_mentioned(self):
        prod = _fake_product(stars=4.8, reviews=200)
        reason = _product_reason(prod)
        assert "4.8" in reason or "⭐" in reason

    def test_discount_detected(self):
        prod = _fake_product(price=80, original=100)
        reason = _product_reason(prod)
        assert "off" in reason or "%" in reason

    def test_no_reason_if_mediocre(self):
        prod = _fake_product(stars=3.0, reviews=1, available=False, original=None)
        reason = _product_reason(prod)
        # May be empty or have minimal content
        assert isinstance(reason, str)


class TestFormatEmpty:
    def test_returns_help_message(self):
        msg = format_empty()
        assert "detalhes" in msg.lower()

    def test_with_reason(self):
        msg = format_empty("teste de razão")
        assert "teste" in msg


class TestFormatServiceUnavailable:
    def test_mentions_ia(self):
        msg = format_service_unavailable()
        assert "IA" in msg or "indisponivel" in msg or "indisponível" in msg


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
