"""
Demographic profile mapping for cold-start recommendations.
Categories match exactly the crm-products.jsonl catalog (latin-1 encoded).
"""

# ─── Category affinity by sex ────────────────────────────────────────
_SEX_AFFINITY = {
    "M": {
        "Esportivo":               9,
        "Masculino":               9,
        "Bebidas":                 8,
        "Camisetas":               8,
        "Camisas":                 7,
        "Calçados":                7,
        "Acessórios":              6,
        "Presente":                5,
        "Cozinha":                 4,
        "Utilidades Domésticas":   4,
        "Infantil":                4,
        "Calças":                  5,
    },
    "F": {
        "Feminino":                9,
        "Calçados":                8,
        "Roupas":                  8,
        "Acessórios":              8,
        "Presente":                8,
        "Cozinha":                 7,
        "Utilidades Domésticas":   7,
        "Infantil":                6,
        "Camisetas":               5,
        "Bebidas":                 5,
        "Unissex":                 5,
    },
}

# ─── Category affinity by age range ─────────────────────────────────
_AGE_AFFINITY = {
    (0, 17): {
        "Infantil":    10,
        "Esportivo":    8,
        "Camisetas":    7,
        "Calçados":     7,
        "Acessórios":   6,
        "Presente":     7,
        "Bebidas":      3,
        "Roupas":       6,
        "Unissex":      5,
    },
    (18, 25): {
        "Esportivo":    9,
        "Camisetas":    8,
        "Calçados":     8,
        "Bebidas":      7,
        "Acessórios":   7,
        "Presente":     6,
        "Masculino":    6,
        "Feminino":     6,
        "Roupas":       6,
        "Camisas":      6,
        "Calças":       5,
    },
    (26, 35): {
        "Bebidas":               8,
        "Presente":              8,
        "Cozinha":               7,
        "Utilidades Domésticas": 7,
        "Esportivo":             7,
        "Calçados":              6,
        "Roupas":                6,
        "Acessórios":            6,
        "Camisetas":             5,
        "Infantil":              5,
        "Feminino":              5,
    },
    (36, 50): {
        "Presente":              9,
        "Bebidas":               8,
        "Cozinha":               8,
        "Utilidades Domésticas": 8,
        "Esportivo":             6,
        "Calçados":              6,
        "Infantil":              6,
        "Roupas":                5,
        "Acessórios":            5,
    },
    (51, 120): {
        "Presente":              9,
        "Bebidas":               8,
        "Cozinha":               8,
        "Utilidades Domésticas": 7,
        "Calçados":              5,
        "Acessórios":            5,
        "Roupas":                4,
    },
}

# ─── Region price multiplier ─────────────────────────────────────────
_REGION_PRICE = {
    "SP": 1.3, "RJ": 1.2, "MG": 1.0, "ES": 1.0,
    "PR": 1.1, "SC": 1.1, "RS": 1.1,
    "DF": 1.4, "GO": 1.0, "MT": 1.0, "MS": 1.0,
    "BA": 0.8, "PE": 0.8, "CE": 0.75, "MA": 0.7,
    "PB": 0.7, "PI": 0.65, "RN": 0.75, "AL": 0.7, "SE": 0.7,
    "AM": 0.8, "PA": 0.75, "AC": 0.65, "AP": 0.65,
    "RO": 0.7, "RR": 0.65, "TO": 0.7,
}

_AGE_PRICE_RANGE = {
    (0, 17):   (20,   200),
    (18, 25):  (30,   400),
    (26, 35):  (40,   800),
    (36, 50):  (50,  1000),
    (51, 120): (30,   600),
}


def _get_age_bracket(age: int):
    for bracket in _AGE_AFFINITY:
        if bracket[0] <= age <= bracket[1]:
            return bracket
    return (26, 35)


def get_demographic_profile(age: int, sex: str, region: str) -> dict:
    sex    = (sex or "M").upper()[0]
    region = (region or "SP").upper().strip()
    age    = max(0, min(120, int(age or 25)))

    bracket    = _get_age_bracket(age)
    sex_scores = _SEX_AFFINITY.get(sex, _SEX_AFFINITY["M"])
    age_scores = _AGE_AFFINITY.get(bracket, {})

    combined: dict[str, float] = {}
    for cat in set(sex_scores) | set(age_scores):
        combined[cat] = sex_scores.get(cat, 0) * 0.4 + age_scores.get(cat, 0) * 0.6

    top_cats     = sorted(combined, key=combined.__getitem__, reverse=True)[:8]
    search_query = ", ".join(top_cats[:4])

    base_min, base_max = _AGE_PRICE_RANGE.get(bracket, (30, 500))
    multiplier = _REGION_PRICE.get(region, 1.0)

    return {
        "categories":   top_cats,
        "search_query": search_query,
        "price_min":    round(base_min * multiplier, 2),
        "price_max":    round(base_max * multiplier, 2),
        "weights":      {c: combined[c] for c in top_cats},
    }
