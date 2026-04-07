"""
Unit tests for intent_router.py — verifies routing decisions are correct.

Key invariant: the router NEVER calls LLM by itself — it only decides.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from intent_router import route, RouteDecision, merge_llm_profile
from intent_extractor import extract_intent


class TestRouterHighConfidence:
    def test_complete_query_routes_local_only(self):
        """High-confidence query should skip LLM entirely."""
        verdict = route("presente para minha filha de 8 anos ate R$100 com boneca")
        assert verdict.decision == RouteDecision.LOCAL_ONLY
        assert not verdict.should_call_llm
        assert verdict.confidence >= 0.5

    def test_explicit_category_and_budget(self):
        verdict = route("vinho ate 150 reais")
        # Should be at least local expansion
        assert verdict.decision in (
            RouteDecision.LOCAL_ONLY,
            RouteDecision.LOCAL_WITH_EXPANSION,
        )
        assert not verdict.should_call_llm


class TestRouterMediumConfidence:
    def test_single_signal(self):
        """Single category = medium confidence."""
        verdict = route("quero um perfume")
        assert verdict.decision == RouteDecision.LOCAL_WITH_EXPANSION
        assert not verdict.should_call_llm


class TestRouterLowConfidence:
    def test_vague_escalates_to_llm(self):
        # Truly vague query with no category signal — should escalate
        verdict = route("blablabla xyz xxx qualquer coisa")
        assert verdict.decision == RouteDecision.LLM_FALLBACK
        assert verdict.should_call_llm

    def test_llm_disabled_flag(self):
        """When llm_enabled=False, never escalate."""
        verdict = route("blablabla xyz qualquer coisa", llm_enabled=False)
        assert verdict.decision == RouteDecision.LLM_DISABLED
        assert not verdict.should_call_llm

    def test_force_local(self):
        """force_local=True blocks LLM even on low confidence."""
        verdict = route("algo xyz qualquer", force_local=True)
        assert verdict.decision == RouteDecision.LOCAL_WITH_EXPANSION
        assert not verdict.should_call_llm


class TestRouterThresholds:
    def test_custom_threshold_forces_llm(self):
        """Raising high threshold should force more LLM calls."""
        # With very strict threshold, even clear queries might escalate
        verdict = route("vinho", high_threshold=0.9, med_threshold=0.5)
        # "vinho" alone is around 0.20 confidence
        assert verdict.decision in (
            RouteDecision.LLM_FALLBACK,
            RouteDecision.LOCAL_WITH_EXPANSION,
        )

    def test_permissive_threshold_blocks_llm(self):
        """Lowering med threshold makes almost everything local."""
        verdict = route("algo xyz", med_threshold=0.0)
        assert verdict.decision in (
            RouteDecision.LOCAL_WITH_EXPANSION,
            RouteDecision.LOCAL_ONLY,
        )
        assert not verdict.should_call_llm


class TestRouterAuditTrail:
    def test_decision_has_reason(self):
        verdict = route("vinho caro")
        assert verdict.reason
        assert "confidence" in verdict.reason

    def test_signals_preserved(self):
        verdict = route("presente para minha filha de 8 anos com vinho")
        assert len(verdict.signals) > 0

    def test_to_dict_serializable(self):
        verdict = route("vinho")
        d = verdict.to_dict()
        assert d["decision"]
        assert "intent" in d
        assert "signals" in d


class TestMergeLLMProfile:
    def test_local_signals_preserved(self):
        """Local data should win over LLM when both present."""
        intent = extract_intent("minha filha de 8 anos ate 100")
        llm_data = {
            "age": 99,  # wrong — should be rejected
            "sex": "M",  # wrong
            "category": "Brinquedos",
            "price_max": 500,  # wrong
        }
        merged = merge_llm_profile(intent, llm_data)
        assert merged["age"] == 8  # local wins
        assert merged["sex"] == "F"  # local wins
        assert merged["price_max"] == 100  # local wins

    def test_llm_fills_gaps(self):
        """LLM should only fill what local didn't find."""
        intent = extract_intent("preciso de algo")  # no age/sex/budget
        llm_data = {
            "age": 30,
            "sex": "F",
            "category": "Perfumaria",
        }
        merged = merge_llm_profile(intent, llm_data)
        assert merged["age"] == 30  # LLM filled
        assert merged["sex"] == "F"  # LLM filled
        assert merged["category"] == "Perfumaria"  # LLM filled


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
