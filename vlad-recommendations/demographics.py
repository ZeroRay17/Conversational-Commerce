"""
Demographic profile mapping for cold-start recommendations.
Maps (age, sex, region) -> preferred categories, price range, search terms.
"""

# ─── Category affinity scores by sex ─────────────────────────────────
# Higher score = stronger affinity. Scale: 0-10
_SEX_AFFINITY = {
    "M": {
        "Video Games": 9, "Computers": 9, "Computer Monitors": 8,
        "Office Electronics": 7, "Headphones & Earbuds": 8,
        "Wearable Technology": 7, "Men's Shoes": 9, "Men's Clothing": 9,
        "Men's Accessories": 8, "Boys' Watches": 6,
        "Automotive Tools & Equipment": 8, "Automotive Exterior Accessories": 7,
        "Automotive Tires & Wheels": 7, "Car Care": 7,
        "Hardware": 6, "Industrial Power & Hand Tools": 7,
        "Industrial Hardware": 5, "Sports & Outdoor Play Toys": 6,
        "Televisions & Video Products": 7, "Backpacks": 5,
        "Furniture": 4, "Light Bulbs": 3,
    },
    "F": {
        "Makeup": 9, "Foot, Hand & Nail Care Products": 8,
        "Shaving & Hair Removal Products": 7,
        "Wellness & Relaxation Products": 8,
        "Pregnancy & Maternity Products": 6,
        "Girls' Jewelry": 7, "Girls' Clothing": 7,
        "Baby": 6, "Baby Gifts": 6, "Baby & Toddler Toys": 5,
        "Bedding": 6, "Furniture": 5, "Kids' Furniture": 5,
        "Household Cleaning Supplies": 5, "Wall Art": 5,
        "Backpacks": 5, "Luggage": 5, "Suitcases": 5,
        "Headphones & Earbuds": 5, "Wearable Technology": 5,
        "Puzzles": 4, "Fabric Decorating": 5,
    },
}

# ─── Category affinity by age range ──────────────────────────────────
_AGE_AFFINITY = {
    (0, 17): {
        "Video Games": 10, "Toys & Games": 10, "Puzzles": 8,
        "Boys' Clothing": 7, "Girls' Clothing": 7,
        "Baby & Toddler Toys": 6, "Sports & Outdoor Play Toys": 8,
        "Dolls & Accessories": 6, "Kids' Play Boats": 5,
        "Kids' Play Tractors": 5, "Backpacks": 6,
        "Nintendo Switch Consoles, Games & Accessories": 9,
        "PlayStation 4 Games, Consoles & Accessories": 9,
        "Xbox 360 Games, Consoles & Accessories": 7,
        "Headphones & Earbuds": 7, "Wearable Technology": 6,
    },
    (18, 25): {
        "Video Games": 9, "Headphones & Earbuds": 9,
        "Wearable Technology": 8, "Computers": 8, "Computer Monitors": 7,
        "Televisions & Video Products": 6,
        "Men's Clothing": 6, "Girls' Clothing": 6,
        "Men's Shoes": 6, "Backpacks": 7,
        "Sports & Outdoor Play Toys": 6, "Makeup": 5,
        "Nintendo Switch Consoles, Games & Accessories": 8,
        "PlayStation 4 Games, Consoles & Accessories": 8,
        "Smart Home: Voice Assistants and Hubs": 5,
    },
    (26, 35): {
        "Computers": 8, "Computer Monitors": 7, "Office Electronics": 7,
        "Headphones & Earbuds": 7, "Wearable Technology": 7,
        "Televisions & Video Products": 7,
        "Furniture": 7, "Bedding": 6, "Wall Art": 5,
        "Automotive Tools & Equipment": 6, "Car Care": 6,
        "Baby": 6, "Baby Gifts": 5, "Baby & Toddler Toys": 5,
        "Smart Home: Voice Assistants and Hubs": 6,
        "Smart Home: Security Cameras and Systems": 5,
        "Luggage": 5, "Suitcases": 5, "Backpacks": 5,
        "Household Cleaning Supplies": 4,
    },
    (36, 50): {
        "Furniture": 8, "Kids' Furniture": 7, "Bedding": 6,
        "Household Cleaning Supplies": 6,
        "Automotive Tools & Equipment": 7, "Automotive Exterior Accessories": 6,
        "Car Care": 6, "Hardware": 6,
        "Televisions & Video Products": 6,
        "Smart Home: Security Cameras and Systems": 7,
        "Smart Home: Voice Assistants and Hubs": 6,
        "Industrial Power & Hand Tools": 5,
        "Wellness & Relaxation Products": 5,
        "Office Electronics": 5, "Light Bulbs": 4,
        "Wall Art": 5, "Vacuum Cleaners & Floor Care": 5,
        "Toys & Games": 5, "Baby": 4,
    },
    (51, 120): {
        "Wellness & Relaxation Products": 8,
        "Foot, Hand & Nail Care Products": 6,
        "Furniture": 7, "Bedding": 6, "Light Bulbs": 5,
        "Household Cleaning Supplies": 6,
        "Vacuum Cleaners & Floor Care": 6,
        "Hardware": 5, "Wall Art": 5,
        "Televisions & Video Products": 5,
        "Smart Home: Voice Assistants and Hubs": 4,
        "Gift Cards": 5, "Puzzles": 5, "Luggage": 4,
    },
}

# ─── Region-based price multiplier (purchasing power proxy) ──────────
# Base = 1.0 (national average)
_REGION_PRICE = {
    # Southeast - higher purchasing power
    "SP": 1.3, "RJ": 1.2, "MG": 1.0, "ES": 1.0,
    # South
    "PR": 1.1, "SC": 1.1, "RS": 1.1,
    # Central-West
    "DF": 1.4, "GO": 1.0, "MT": 1.0, "MS": 1.0,
    # Northeast
    "BA": 0.8, "PE": 0.8, "CE": 0.75, "MA": 0.7,
    "PB": 0.7, "PI": 0.65, "RN": 0.75, "AL": 0.7, "SE": 0.7,
    # North
    "AM": 0.8, "PA": 0.75, "AC": 0.65, "AP": 0.65,
    "RO": 0.7, "RR": 0.65, "TO": 0.7,
}

# Base price range (will be adjusted by region multiplier)
_AGE_PRICE_RANGE = {
    (0, 17):   (5,    150),
    (18, 25):  (10,   300),
    (26, 35):  (15,   600),
    (36, 50):  (20,   800),
    (51, 120): (10,   500),
}


def _get_age_bracket(age: int):
    for bracket in _AGE_AFFINITY:
        if bracket[0] <= age <= bracket[1]:
            return bracket
    return (26, 35)  # default


def get_demographic_profile(age: int, sex: str, region: str) -> dict:
    """
    Build a recommendation profile from demographics.

    Returns:
        {
            "categories": [str, ...],      # top categories (sorted by combined score)
            "search_query": str,           # semantic search query for vector matching
            "price_min": float,
            "price_max": float,
            "weights": {category: score},  # raw combined scores
        }
    """
    sex = (sex or "M").upper()[0]
    region = (region or "SP").upper().strip()
    age = max(0, min(120, int(age or 25)))

    bracket = _get_age_bracket(age)

    # Combine sex + age affinity scores
    sex_scores = _SEX_AFFINITY.get(sex, _SEX_AFFINITY["M"])
    age_scores = _AGE_AFFINITY.get(bracket, {})

    combined = {}
    all_cats = set(sex_scores) | set(age_scores)
    for cat in all_cats:
        s = sex_scores.get(cat, 0)
        a = age_scores.get(cat, 0)
        # Weight: 40% sex, 60% age (age is more predictive of intent)
        combined[cat] = s * 0.4 + a * 0.6

    # Sort by combined score, take top 8
    top_cats = sorted(combined, key=combined.get, reverse=True)[:8]

    # Build semantic query from top categories (for vector search)
    search_query = ", ".join(top_cats[:4])

    # Price range adjusted by region
    base_min, base_max = _AGE_PRICE_RANGE.get(bracket, (10, 500))
    multiplier = _REGION_PRICE.get(region, 1.0)
    price_min = round(base_min * multiplier, 2)
    price_max = round(base_max * multiplier, 2)

    return {
        "categories": top_cats,
        "search_query": search_query,
        "price_min": price_min,
        "price_max": price_max,
        "weights": {c: combined[c] for c in top_cats},
    }
