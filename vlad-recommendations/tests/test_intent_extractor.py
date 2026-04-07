"""
Unit tests for intent_extractor.py — the heart of the LLM reduction.

These tests verify that common Brazilian Portuguese queries are correctly
parsed without any LLM call, with appropriate confidence scores.

Run with: python -m pytest tests/test_intent_extractor.py -v
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from intent_extractor import (
    extract_intent,
    extract_age,
    extract_sex,
    extract_budget,
    extract_categories,
    extract_region,
    extract_occasion,
    extract_negations,
    intent_to_profile,
)


# ═══════════════════════════════════════════════════════════════════
#  Age extraction
# ═══════════════════════════════════════════════════════════════════


class TestAge:
    def test_direct_age(self):
        age, boost = extract_age("meu filho tem 8 anos")
        assert age == 8
        assert boost > 0

    def test_age_with_aninhos(self):
        age, _ = extract_age("minha filha de 3 aninhos")
        assert age == 3

    def test_age_in_months_returns_zero(self):
        age, _ = extract_age("meu bebe de 6 meses")
        assert age == 0

    def test_recem_nascido(self):
        age, _ = extract_age("presente para recem nascido")
        assert age == 0

    def test_crianca_keyword(self):
        age, _ = extract_age("quero algo para crianca")
        assert age == 8

    def test_adolescente(self):
        age, _ = extract_age("presente para adolescente")
        assert age == 15

    def test_idoso(self):
        age, _ = extract_age("para minha vovó")
        assert age == 70

    def test_no_age(self):
        age, boost = extract_age("preciso de um presente")
        assert age is None
        assert boost == 0

    def test_out_of_range_ignored(self):
        age, _ = extract_age("um produto de 500 anos")
        # 500 > 120, should be rejected
        assert age is None


# ═══════════════════════════════════════════════════════════════════
#  Sex/recipient extraction
# ═══════════════════════════════════════════════════════════════════


class TestSex:
    def test_female_explicit(self):
        sex, boost, rec = extract_sex("presente para minha filha")
        assert sex == "F"
        assert rec == "filha"
        assert boost > 0

    def test_male_explicit(self):
        sex, boost, rec = extract_sex("presente para meu filho")
        assert sex == "M"
        assert rec == "filho"

    def test_namorada(self):
        sex, _, rec = extract_sex("aniversario da minha namorada")
        assert sex == "F"
        assert rec == "namorada"

    def test_marido(self):
        sex, _, rec = extract_sex("presente pro meu marido")
        assert sex == "M"
        assert rec == "marido"

    def test_explicit_female_keyword(self):
        sex, _, _ = extract_sex("produto feminino")
        assert sex == "F"

    def test_no_sex(self):
        sex, boost, rec = extract_sex("preciso de um presente bom")
        assert sex is None
        assert boost == 0
        assert rec is None


# ═══════════════════════════════════════════════════════════════════
#  Budget extraction
# ═══════════════════════════════════════════════════════════════════


class TestBudget:
    def test_ate_reais(self):
        val, _ = extract_budget("até 150 reais")
        assert val == 150.0

    def test_ate_rs(self):
        val, _ = extract_budget("ate r$ 100")
        assert val == 100.0

    def test_maximo(self):
        val, _ = extract_budget("maximo 300")
        assert val == 300.0

    def test_por_reais(self):
        val, _ = extract_budget("por 50 reais")
        assert val == 50.0

    def test_rs_abbrev(self):
        val, _ = extract_budget("r$200")
        assert val == 200.0

    def test_entre(self):
        val, _ = extract_budget("entre 50 e 150")
        assert val == 150.0

    def test_no_budget(self):
        val, boost = extract_budget("quero um presente legal")
        assert val is None
        assert boost == 0


# ═══════════════════════════════════════════════════════════════════
#  Category extraction (semantic expansion)
# ═══════════════════════════════════════════════════════════════════


class TestCategories:
    def test_direct_keyword(self):
        cats, boost, matched = extract_categories("quero vinho caro")
        assert "Bebidas" in cats
        assert boost > 0
        assert "vinho" in matched

    def test_cozinhar_family(self):
        cats, _, _ = extract_categories("adora cozinhar receitas italianas")
        assert "Cozinha" in cats

    def test_academia_family(self):
        cats, _, _ = extract_categories("vai na academia todo dia")
        assert "Esportivo" in cats

    def test_ficar_bonita_expansion(self):
        """Indirect phrase — should still match via semantic expansion."""
        cats, boost, matched = extract_categories("adora ficar bonita e se cuidar")
        assert boost > 0
        # "bonita" and "cuidar" should map to beauty categories
        assert any(c in cats for c in ["Perfumaria", "Corpo", "Face"])

    def test_gamer(self):
        cats, _, _ = extract_categories("curte videogame e games")
        assert any(c in cats for c in ["Acessórios de Informática", "Brinquedos"])

    def test_child_crianca(self):
        cats, _, _ = extract_categories("presente para crianca")
        assert any(c in cats for c in ["Infantil", "Brinquedos"])

    def test_no_match(self):
        cats, boost, matched = extract_categories("blablabla xyz")
        assert cats == []
        assert boost == 0
        assert matched == []

    def test_accented_categories_returned(self):
        """Catalog uses accented names — mapping must return them."""
        cats, _, _ = extract_categories("ama fazer trilha")
        # Should contain Calcados (accented)
        assert any("Calçados" in c or "Esportivo" in c for c in cats)


# ═══════════════════════════════════════════════════════════════════
#  Region extraction
# ═══════════════════════════════════════════════════════════════════


class TestRegion:
    def test_uf_code(self):
        region, boost = extract_region("moro em sao paulo", "moro em SP")
        assert region == "SP"
        assert boost > 0

    def test_state_name(self):
        region, _ = extract_region("moro em minas gerais", "moro em minas gerais")
        assert region == "MG"

    def test_default(self):
        region, boost = extract_region("presente generico", "presente generico")
        assert region == "SP"  # default
        assert boost == 0


# ═══════════════════════════════════════════════════════════════════
#  Occasion extraction
# ═══════════════════════════════════════════════════════════════════


class TestOccasion:
    def test_aniversario(self):
        occ, _ = extract_occasion("aniversario da minha filha")
        assert occ == "aniversario"

    def test_dia_das_maes(self):
        occ, _ = extract_occasion("presente de dia das maes")
        assert occ == "dia_das_maes"

    def test_natal(self):
        occ, _ = extract_occasion("amigo secreto do trabalho")
        assert occ == "natal"

    def test_no_occasion(self):
        occ, boost = extract_occasion("preciso de algo")
        assert occ is None


# ═══════════════════════════════════════════════════════════════════
#  Negations
# ═══════════════════════════════════════════════════════════════════


class TestNegations:
    def test_sem(self):
        negs = extract_negations("presente sem perfume")
        assert "perfume" in negs

    def test_nao_quero(self):
        negs = extract_negations("nao quero roupa")
        assert "roupa" in negs

    def test_none(self):
        negs = extract_negations("presente legal")
        assert negs == []


# ═══════════════════════════════════════════════════════════════════
#  End-to-end: extract_intent returns high confidence on typical queries
# ═══════════════════════════════════════════════════════════════════


class TestExtractIntentE2E:
    def test_complete_query_high_confidence(self):
        """A query with age, sex, category, budget should have HIGH confidence."""
        intent = extract_intent("presente para minha filha de 8 anos ate R$100 que gosta de boneca")
        assert intent.age == 8
        assert intent.sex == "F"
        assert intent.price_max == 100.0
        assert intent.recipient == "filha"
        assert any("Brinquedos" in c or "Infantil" in c for c in intent.categories)
        assert intent.confidence >= 0.5, f"expected >= 0.5, got {intent.confidence}"

    def test_adult_cooking(self):
        intent = extract_intent("meu pai adora cozinhar e fazer churrasco")
        assert intent.sex == "M"
        assert intent.recipient == "pai"
        assert "Cozinha" in intent.categories
        assert intent.confidence >= 0.25

    def test_namorada_perfume(self):
        intent = extract_intent("presente para namorada com perfume ate 200")
        assert intent.sex == "F"
        assert intent.recipient == "namorada"
        assert "Perfumaria" in intent.categories
        assert intent.price_max == 200.0
        assert intent.confidence >= 0.5

    def test_empty_query_zero_confidence(self):
        intent = extract_intent("")
        assert intent.confidence == 0.0

    def test_vague_query_low_confidence(self):
        """Query that gives no clear signal should have LOW confidence."""
        intent = extract_intent("algo legal bacana")
        assert intent.confidence < 0.25

    def test_single_category_medium_confidence(self):
        """Single category mention = medium confidence."""
        intent = extract_intent("quero um vinho")
        assert "Bebidas" in intent.categories
        assert 0.10 <= intent.confidence < 0.50

    def test_age_inference_child_without_category(self):
        """Explicit child age should default categories to toys."""
        intent = extract_intent("presente para o filho de 6 anos do meu amigo")
        assert intent.age == 6
        assert any(c in intent.categories for c in ["Brinquedos", "Infantil"])

    def test_signals_trail_populated(self):
        """Signals list should be populated for auditability."""
        intent = extract_intent("presente para minha mae que gosta de cozinhar")
        assert len(intent.signals) > 0
        assert any("sex" in s or "recipient" in s for s in intent.signals)


# ═══════════════════════════════════════════════════════════════════
#  Profile conversion
# ═══════════════════════════════════════════════════════════════════


class TestProfileConversion:
    def test_to_profile_defaults(self):
        intent = extract_intent("")
        profile = intent_to_profile(intent)
        assert profile["age"] == 25
        assert profile["sex"] == "M"
        assert profile["region"] == "SP"

    def test_to_profile_preserves_data(self):
        intent = extract_intent("minha filha de 8 anos em RJ ate R$100")
        profile = intent_to_profile(intent)
        assert profile["age"] == 8
        assert profile["sex"] == "F"
        assert profile["region"] == "RJ"
        assert profile["price_max"] == 100.0
        assert profile["_source"] == "local"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
