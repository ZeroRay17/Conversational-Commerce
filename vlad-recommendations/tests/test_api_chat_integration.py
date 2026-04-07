"""
Integration tests for /api/chat — verifies cascade pipeline works end-to-end
with and without LLM.

These tests hit the real Flask app in test mode but NEVER call OpenAI
(we force USE_LLM=False via env before import).

Run with: python -m pytest tests/test_api_chat_integration.py -v
"""
import sys
import os

# Force local-only mode for these tests BEFORE importing anything
os.environ["USE_LLM"] = "false"
os.environ["USE_LLM_CHAT_EXTRACT"] = "false"
os.environ["USE_LLM_CHAT_FORMAT"] = "false"
os.environ["USE_LLM_GIFT"] = "false"

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from app import app as flask_app


@pytest.fixture
def client():
    flask_app.config["TESTING"] = True
    with flask_app.test_client() as c:
        yield c


class TestChatLocalOnly:
    def test_missing_message(self, client):
        r = client.post("/api/chat", json={})
        assert r.status_code == 400
        data = r.get_json()
        assert "error" in data
        assert "request_id" in data

    def test_empty_message(self, client):
        r = client.post("/api/chat", json={"message": "   "})
        assert r.status_code == 400

    def test_message_too_long(self, client):
        long_msg = "a" * 3000
        r = client.post("/api/chat", json={"message": long_msg})
        assert r.status_code == 400

    def test_high_confidence_query_no_llm(self, client):
        """Query with clear signals should resolve locally."""
        r = client.post("/api/chat", json={
            "message": "presente para minha filha de 8 anos ate R$100 que gosta de boneca"
        })
        assert r.status_code == 200
        data = r.get_json()
        assert data["extraction_source"] == "local"
        assert data["format_source"] == "template"
        assert data["router"]["decision"] in ("local_only", "local_expand")
        assert not data["router"]["should_call_llm"]
        assert len(data["products"]) > 0

    def test_response_has_request_id(self, client):
        r = client.post("/api/chat", json={"message": "vinho"})
        data = r.get_json()
        assert "request_id" in data
        assert len(data["request_id"]) == 12
        # Header also present
        assert "X-Request-Id" in r.headers

    def test_timings_reported(self, client):
        r = client.post("/api/chat", json={"message": "cerveja"})
        data = r.get_json()
        assert "timings" in data
        assert "total_ms" in data["timings"]
        assert "route_ms" in data["timings"]
        # No LLM timings since LLM is disabled
        assert "llm_extract_ms" not in data["timings"]
        assert "llm_format_ms" not in data["timings"]

    def test_vague_query_disabled_llm(self, client):
        """When LLM disabled, even vague queries must return something."""
        r = client.post("/api/chat", json={"message": "algo legal"})
        assert r.status_code == 200
        data = r.get_json()
        assert data["extraction_source"] == "local"
        # Router should be DISABLED decision
        assert data["router"]["decision"] == "llm_disabled"
        # Should still return products from fallback
        assert "products" in data

    def test_cache_hit_on_second_call(self, client):
        msg = "presente para meu pai que gosta de churrasco"
        r1 = client.post("/api/chat", json={"message": msg})
        r2 = client.post("/api/chat", json={"message": msg})
        d1 = r1.get_json()
        d2 = r2.get_json()
        # Second call should be cached (different rid, same reply)
        assert d2.get("cached") is True
        assert d1["reply"] == d2["reply"]


class TestChatBudgetFiltering:
    def test_budget_enforced(self, client):
        r = client.post("/api/chat", json={
            "message": "presente ate R$ 50 para amigo"
        })
        data = r.get_json()
        assert r.status_code == 200
        # All products should be <= 50 (if at least 4 found)
        products = [item["product"] for item in data.get("products", [])]
        if len(products) >= 4:
            prices = [p.get("effective_price") or 0 for p in products]
            # allow 0 (no price) but real prices must be <= 50
            valid = [p for p in prices if p > 0]
            if valid:
                assert max(valid) <= 50, f"budget violated: {max(valid)}"


class TestChatCategoryFiltering:
    def test_drinks_category(self, client):
        r = client.post("/api/chat", json={"message": "vinho italiano caro"})
        data = r.get_json()
        products = data.get("products", [])
        assert len(products) > 0
        # Top result should be from Bebidas category
        top_cat = products[0]["product"]["category_name"]
        assert top_cat == "Bebidas" or "Bebida" in top_cat


class TestHealthEndpoint:
    def test_health_returns_feature_flags(self, client):
        r = client.get("/api/health")
        assert r.status_code == 200
        data = r.get_json()
        assert "feature_flags" in data
        assert "circuit_breaker" in data
        assert data["feature_flags"]["use_llm"] is False


class TestMetricsEndpoints:
    def test_metrics_endpoint(self, client):
        # Generate some activity first
        client.post("/api/chat", json={"message": "vinho"})
        r = client.get("/api/metrics")
        assert r.status_code == 200
        data = r.get_json()
        assert "counters" in data
        assert "histograms" in data
        assert "derived" in data

    def test_metrics_llm_endpoint(self, client):
        r = client.get("/api/metrics/llm")
        assert r.status_code == 200
        data = r.get_json()
        assert "circuit_breaker" in data
        assert "extract_cache" in data
        assert "recent_calls" in data
        assert "derived" in data


class TestGiftIntegration:
    def test_gift_local_only(self, client):
        r = client.post("/api/recommend/gift", json={
            "habits": [
                "adora cozinhar receitas italianas",
                "vai na academia todo dia",
                "ama ouvir musica e tocar violao",
            ],
            "budget": 200,
        })
        assert r.status_code == 200
        data = r.get_json()
        assert data["extraction_method"] in ("keywords", "keywords (local sufficient)")
        assert data["found"] > 0

    def test_gift_ai_denied_by_flag(self, client):
        """With USE_LLM_GIFT=false, ai is silently disabled."""
        r = client.post("/api/recommend/gift", json={
            "habits": ["cozinhar", "academia", "musica"],
            "use_ai": True,  # requested but flag is off
        })
        data = r.get_json()
        # Should return keywords, not ai
        assert "ai" not in data["extraction_method"] or "fallback" in data["extraction_method"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
