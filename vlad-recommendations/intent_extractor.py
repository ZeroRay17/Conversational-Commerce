"""
Local rule-based intent extraction for Brazilian Portuguese e-commerce queries.

Replaces ~80% of OpenAI extract_profile calls with deterministic rules.
Extracts: age, sex, region, budget, category, query terms, negative constraints,
occasion, recipient — all with an explicit confidence score (0.0 - 1.0).

Design principles:
- Pure functions, no I/O, easy to test and benchmark
- Every rule is explicit and auditable
- Returns confidence so caller can decide whether to escalate to LLM
- Zero external dependencies (stdlib only)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict
from typing import Any

from utils import normalize_text

# ═══════════════════════════════════════════════════════════════════
#  Category semantic expansion (hand-tuned for PT-BR catalog)
# ═══════════════════════════════════════════════════════════════════

# Maps keywords/synonyms to real catalog category names (accented).
# Order matters: more specific keywords first.
_CATEGORY_KEYWORDS: list[tuple[list[str], list[str]]] = [
    # Children (highest priority — must match before generic categories)
    (["bebe", "recem nascido", "recem-nascido", "newborn", "nenem"],
     ["Bebê", "Infantil", "Brinquedos"]),
    (["crianca", "criança", "infantil", "filho", "filha", "menino", "menina",
      "sobrinho", "sobrinha", "neto", "neta", "afilhado", "afilhada",
      "garotinho", "garotinha"],
     ["Infantil", "Brinquedos"]),
    (["boneca", "barbie", "princesa"],
     ["Brinquedos", "Infantil"]),
    (["carrinho", "caminhao", "caminhão", "trator", "trenzinho"],
     ["Brinquedos", "Infantil"]),
    (["lego", "bloco de montar", "quebra cabeca", "quebra-cabeca", "puzzle"],
     ["Brinquedos"]),
    (["brinquedo", "brinquedinho"],
     ["Brinquedos"]),
    (["fralda", "mamadeira", "chupeta"],
     ["Bebê", "Infantil"]),

    # Drinks
    (["vinho", "espumante", "champagne", "champanhe", "prosecco"],
     ["Bebidas", "Presente"]),
    (["cerveja", "chopp", "chope", "ipa", "lager"],
     ["Bebidas"]),
    (["whisky", "whiskey", "bourbon", "scotch"],
     ["Bebidas", "Presente"]),
    (["vodka", "gin", "cachaca", "cachaça", "rum", "tequila", "licor"],
     ["Bebidas", "Presente"]),
    (["drink", "coquetel", "drinks"],
     ["Bebidas", "Presente"]),
    (["cafe", "café", "cafeteira", "expresso", "cappuccino"],
     ["Bebidas", "Cozinha", "Alimentos"]),
    (["cha", "chá", "infusao", "infusão"],
     ["Bebidas", "Alimentos"]),
    (["bebida", "bar"],
     ["Bebidas", "Presente"]),

    # Beauty & cosmetics
    (["perfume", "fragrancia", "fragrância", "colonia", "colônia", "eau"],
     ["Perfumaria"]),
    (["maquiagem", "batom", "rimel", "rímel", "base", "blush", "po compacto",
      "delineador", "sombra"],
     ["Face", "Corpo"]),
    (["skincare", "sericina", "serum", "sérum", "hidratante facial",
      "protetor solar", "creme facial"],
     ["Face", "Corpo"]),
    (["shampoo", "condicionador", "mascara capilar", "creme para cabelo"],
     ["Cabelo"]),
    (["cabelo"],
     ["Cabelo"]),
    (["creme", "hidratante", "locao", "loção", "oleo corporal"],
     ["Corpo"]),
    (["beleza", "autocuidado", "self care", "spa"],
     ["Perfumaria", "Corpo", "Face"]),
    (["bonita", "bonito"],
     ["Perfumaria", "Corpo", "Face"]),

    # Fitness / Sports
    (["academia", "malhar", "musculacao", "musculação", "treino", "treinar",
      "fitness", "gym", "hipertrofia"],
     ["Esportivo", "Suplementos Alimentares"]),
    (["whey", "proteina", "proteína", "creatina", "suplemento"],
     ["Suplementos Alimentares"]),
    (["correr", "corrida", "runner", "running"],
     ["Esportivo", "Calçados"]),
    (["tenis de corrida", "tênis de corrida"],
     ["Calçados", "Esportivo"]),
    (["futebol", "chuteira"],
     ["Esportivo", "Calçados"]),
    (["ciclismo", "bicicleta", "bike", "pedal", "pedalar"],
     ["Esportivo", "Atividade ao ar livre"]),
    (["yoga", "pilates", "alongamento", "meditacao", "meditação"],
     ["Esportivo"]),
    (["natacao", "natação", "nadar", "piscina"],
     ["Esportivo"]),
    (["crossfit", "hiit"],
     ["Esportivo"]),
    (["skate", "skatista"],
     ["Esportivo", "Calçados"]),
    (["surf", "surfe", "surfista", "prancha"],
     ["Esportivo"]),
    (["basquete", "volei", "vôlei", "volleyball", "handebol"],
     ["Esportivo"]),
    (["boxe", "muay thai", "jiu jitsu", "jiu-jitsu", "karate", "karatê", "mma"],
     ["Esportivo"]),
    (["trilha", "caminhada", "escalada", "camping", "acampar", "aventura"],
     ["Atividade ao ar livre", "Esportivo", "Calçados"]),
    (["exercicio", "exercício", "atividade fisica", "atividade física", "esporte"],
     ["Esportivo"]),

    # Cooking & food
    (["cozinhar", "cozinha", "chef", "gastronomia", "culinaria", "culinária",
      "receita", "cozinheiro", "cozinheira", "gourmet"],
     ["Cozinha", "Utilidades Domésticas", "Alimentos"]),
    (["panela", "frigideira", "wok", "caldeirao", "caldeirão"],
     ["Cozinha", "Utilidades Domésticas"]),
    (["faca", "conjunto de facas"],
     ["Cozinha", "Utilidades Domésticas"]),
    (["churrasco", "churrasqueira", "espeto", "brasa", "carne assada"],
     ["Cozinha", "Utilidades Domésticas"]),
    (["confeitaria", "bolo", "doce", "chocolate", "brigadeiro", "padaria", "padeiro"],
     ["Cozinha", "Alimentos"]),
    (["alimento", "comida", "tempero", "condimento"],
     ["Alimentos", "Cozinha"]),

    # Tech / Gaming
    (["gamer", "games", "gaming", "videogame", "jogar video game", "console"],
     ["Acessórios de Informática", "Brinquedos"]),
    (["playstation", "ps4", "ps5", "xbox", "nintendo", "switch"],
     ["Acessórios de Informática"]),
    (["headset", "fone gamer", "mouse gamer", "teclado gamer"],
     ["Acessórios de Informática"]),
    (["computador", "notebook", "laptop", "pc", "desktop"],
     ["Acessórios de Informática"]),
    (["programar", "programador", "desenvolvedor", "dev", "coding"],
     ["Acessórios de Informática"]),
    (["tecnologia", "tech", "geek", "nerd"],
     ["Acessórios de Informática", "Celular e Smartphone"]),
    (["celular", "smartphone", "iphone", "android"],
     ["Celular e Smartphone"]),
    (["fone", "headphone", "earphone", "earbud", "airpod", "audio", "áudio"],
     ["Áudio"]),
    (["caixa de som", "speaker", "soundbar"],
     ["Áudio"]),

    # Music
    (["musica", "música", "musical", "melomano", "melômano", "musico", "músico"],
     ["Áudio", "Presente"]),
    (["violao", "violão", "guitarra", "baixo", "bateria", "piano", "teclado musical"],
     ["Presente", "Áudio"]),
    (["show", "concerto", "festival"],
     ["Áudio", "Acessórios"]),
    (["instrumento"],
     ["Presente", "Áudio"]),

    # Reading / Writing
    (["ler", "leitura", "livro", "leitor", "leitora", "biblioteca"],
     ["Papelaria", "Presente"]),
    (["escrever", "escritor", "caneta", "caderno", "agenda"],
     ["Papelaria"]),
    (["estudante", "estudo", "estudar", "universidade", "faculdade"],
     ["Papelaria"]),

    # Home & decor
    (["decoracao", "decoração", "decorar", "interior"],
     ["Decoração", "Quarto"]),
    (["casa", "apartamento", "lar", "domestico", "doméstico"],
     ["Decoração", "Utilidades Domésticas", "Quarto"]),
    (["jardinagem", "jardim", "planta", "flor", "flores"],
     ["Utilidades Domésticas", "Decoração"]),
    (["quarto", "cama", "colchao", "colchão", "travesseiro", "lencol", "lençol"],
     ["Quarto"]),

    # Art / Crafts
    (["pintar", "pintura", "desenho", "desenhar", "arte", "artista"],
     ["Papelaria", "Presente"]),
    (["artesanato", "croche", "crochê", "trico", "tricô", "bordado"],
     ["Papelaria", "Presente"]),

    # Travel / Outdoor
    (["viagem", "viajar", "viajante", "turismo"],
     ["Calçados", "Acessórios", "Roupas"]),
    (["mochila", "mochileiro", "mala"],
     ["Acessórios", "Atividade ao ar livre"]),

    # Pets
    (["cachorro", "cao", "cão", "dog", "filhote"],
     ["Presente", "Acessórios"]),
    (["gato", "gata", "felino"],
     ["Presente", "Acessórios"]),
    (["pet", "animal de estimacao", "animal de estimação"],
     ["Presente", "Acessórios"]),

    # Photo / Video
    (["foto", "fotografia", "fotografar", "fotografo", "fotógrafo", "camera",
      "câmera", "fotografica", "fotográfica"],
     ["Acessórios de Informática", "Presente"]),
    (["filmar", "video", "vídeo", "vlog", "youtube", "youtuber", "streamer"],
     ["Acessórios de Informática", "Áudio"]),
    (["cinema", "filme", "movie", "netflix", "streaming", "serie", "série"],
     ["Presente"]),

    # Fashion
    (["moda", "fashion", "estilo", "estilosa", "estiloso"],
     ["Roupas", "Calçados", "Acessórios"]),
    (["roupa", "vestido", "camisa", "camiseta", "blusa", "calça", "bermuda",
      "short", "saia"],
     ["Roupas", "Camisetas"]),
    (["tenis", "tênis", "sapato", "sandalia", "sandália", "chinelo", "bota",
      "calçado", "calcado"],
     ["Calçados"]),
    (["bolsa", "carteira", "cinto", "oculos", "óculos", "relogio", "relógio",
      "joia", "joalheria", "acessorio", "acessório"],
     ["Acessórios"]),

    # Generic gift (lowest priority)
    (["presente", "presentear", "presenteado", "presenteada"],
     ["Presente"]),
]

# ═══════════════════════════════════════════════════════════════════
#  Sex / Gender detection
# ═══════════════════════════════════════════════════════════════════

_FEMALE_TOKENS = frozenset([
    # Direct
    "feminino", "feminina", "mulher", "mulheres", "menina", "garota",
    # Relationships
    "filha", "mae", "mãe", "esposa", "namorada", "noiva", "irma", "irmã",
    "sogra", "avo", "avó", "tia", "prima", "sobrinha", "neta", "afilhada",
    "amiga", "cunhada", "madrinha", "madrasta", "madrasta", "patroa",
    # Roles/titles
    "dama", "senhora", "moca", "moça", "garotinha",
    # Gifts/styles typically female
    "princesa", "bailarina",
])

_MALE_TOKENS = frozenset([
    # Direct
    "masculino", "masculina", "homem", "homens", "menino", "garoto",
    # Relationships
    "filho", "pai", "esposo", "marido", "namorado", "noivo", "irmao", "irmão",
    "sogro", "avo", "avô", "tio", "primo", "sobrinho", "neto", "afilhado",
    "amigo", "cunhado", "padrinho", "padrasto", "patrao", "patrão",
    # Roles/titles
    "senhor", "rapaz", "cara", "moco", "moço", "garotinho",
])

# ═══════════════════════════════════════════════════════════════════
#  Occasion detection
# ═══════════════════════════════════════════════════════════════════

_OCCASION_KEYWORDS: dict[str, list[str]] = {
    "aniversario": ["aniversario", "aniversário", "niver", "bday", "birthday"],
    "dia_das_maes": ["dia das maes", "dia das mães", "dia da mae", "dia da mãe"],
    "dia_dos_pais": ["dia dos pais", "dia do pai"],
    "natal": ["natal", "amigo secreto", "secreto", "papai noel", "christmas"],
    "namoro": ["namorada", "namorado", "namoro", "dia dos namorados", "valentine",
               "aniversario de namoro", "aniversário de namoro"],
    "casamento": ["casamento", "noiva", "noivado", "noivo", "bodas", "lua de mel"],
    "formatura": ["formatura", "formando", "formanda", "diploma"],
    "chá_de_bebe": ["cha de bebe", "chá de bebê", "cha de fraldas"],
}

# ═══════════════════════════════════════════════════════════════════
#  Brazilian state codes
# ═══════════════════════════════════════════════════════════════════

_VALID_UFS = frozenset([
    "AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA", "MG",
    "MS", "MT", "PA", "PB", "PE", "PI", "PR", "RJ", "RN", "RO", "RR",
    "RS", "SC", "SE", "SP", "TO",
])

_STATE_NAMES: dict[str, str] = {
    "acre": "AC", "alagoas": "AL", "amazonas": "AM", "amapa": "AP", "amapá": "AP",
    "bahia": "BA", "ceara": "CE", "ceará": "CE", "distrito federal": "DF",
    "brasilia": "DF", "brasília": "DF", "espirito santo": "ES", "espírito santo": "ES",
    "goias": "GO", "goiás": "GO", "maranhao": "MA", "maranhão": "MA",
    "minas gerais": "MG", "minas": "MG", "mato grosso do sul": "MS",
    "mato grosso": "MT", "para": "PA", "pará": "PA", "paraiba": "PB",
    "paraíba": "PB", "pernambuco": "PE", "piaui": "PI", "piauí": "PI",
    "parana": "PR", "paraná": "PR", "rio de janeiro": "RJ",
    "rio grande do norte": "RN", "rondonia": "RO", "rondônia": "RO",
    "roraima": "RR", "rio grande do sul": "RS", "santa catarina": "SC",
    "sergipe": "SE", "sao paulo": "SP", "são paulo": "SP", "tocantins": "TO",
}

# ═══════════════════════════════════════════════════════════════════
#  Negative constraints (user explicitly says "no X")
# ═══════════════════════════════════════════════════════════════════

_NEGATION_PATTERNS = [
    r"n[aã]o quer\w*",  # "não quero", "não queria"
    r"sem\s+",           # "sem perfume"
    r"odeia\w*",         # "odeia"
    r"detesta\w*",
    r"nada de\s+",       # "nada de roupa"
    r"evit\w+",
]


# ═══════════════════════════════════════════════════════════════════
#  Data structures
# ═══════════════════════════════════════════════════════════════════


@dataclass
class ExtractedIntent:
    """Structured intent extracted from user text with confidence score."""
    age: int | None = None
    sex: str | None = None          # "M" | "F" | None
    region: str = "SP"              # default BR capital
    query: str = ""                 # cleaned search terms
    category: str | None = None     # first match
    categories: list[str] = field(default_factory=list)  # ordered matches
    price_max: float | None = None
    price_min: float | None = None
    occasion: str | None = None
    recipient: str | None = None    # "filha", "namorado", etc
    negations: list[str] = field(default_factory=list)  # excluded terms
    confidence: float = 0.0         # 0.0 - 1.0
    signals: list[str] = field(default_factory=list)  # audit trail

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# ═══════════════════════════════════════════════════════════════════
#  Individual extractors
# ═══════════════════════════════════════════════════════════════════


def extract_age(text_norm: str) -> tuple[int | None, float]:
    """
    Extract age from normalized text.
    Returns (age, confidence_boost).

    Patterns:
      "8 anos", "com 8 anos", "de 8", "8 aninhos"
      "8 meses", "recem nascido", "adulto"
    """
    # "X anos" / "X aninhos"
    m = re.search(r"(\d{1,3})\s*an(?:o|inho)s?\b", text_norm)
    if m:
        age = int(m.group(1))
        if 0 <= age <= 120:
            return age, 0.25

    # "X meses" → treat as infant (age 0)
    m = re.search(r"(\d{1,2})\s*mes(?:es)?\b", text_norm)
    if m:
        months = int(m.group(1))
        if 0 <= months <= 36:
            return 0, 0.20  # baby

    # "com X" / "de X" near age words
    m = re.search(r"(?:com|de|ja tem|já tem)\s+(\d{1,3})\b", text_norm)
    if m:
        age = int(m.group(1))
        if 1 <= age <= 120:
            return age, 0.15

    # Keywords → approximate ages
    if "recem nascido" in text_norm or "recem-nascido" in text_norm or "bebe" in text_norm or "recem nascida" in text_norm:
        return 0, 0.15
    if "crianca" in text_norm or "criança" in text_norm or "infantil" in text_norm:
        return 8, 0.10
    if "adolescente" in text_norm or "teen" in text_norm:
        return 15, 0.10
    if "idoso" in text_norm or "idosa" in text_norm or "vovo" in text_norm or "vovó" in text_norm or "vovô" in text_norm:
        return 70, 0.10

    return None, 0.0


def extract_sex(text_norm: str) -> tuple[str | None, float, str | None]:
    """
    Extract sex and optional recipient.
    Returns (sex, confidence_boost, recipient_token).
    """
    tokens = set(re.findall(r"[a-z]+", text_norm))

    # Find the first matching recipient token for audit
    female_match = tokens & _FEMALE_TOKENS
    male_match = tokens & _MALE_TOKENS

    # Special case: "pais" alone could mean "country" or "parents" — skip
    if "pais" in tokens and "dia" not in text_norm:
        male_match = male_match - {"pais"}

    if female_match and not male_match:
        return "F", 0.20, next(iter(female_match))
    if male_match and not female_match:
        return "M", 0.20, next(iter(male_match))
    if female_match and male_match:
        # Ambiguous — pick the stronger signal (more direct terms win)
        direct_female = {"feminino", "feminina", "mulher", "filha", "esposa",
                         "namorada", "mae"}
        direct_male = {"masculino", "masculina", "homem", "filho", "esposo",
                       "marido", "namorado", "pai"}
        if female_match & direct_female:
            return "F", 0.15, next(iter(female_match & direct_female))
        if male_match & direct_male:
            return "M", 0.15, next(iter(male_match & direct_male))

    return None, 0.0, None


def extract_budget(text_norm: str) -> tuple[float | None, float]:
    """
    Extract max budget from text.
    Returns (price_max, confidence_boost).

    Patterns:
      "ate R$ 100", "até 150 reais", "por 200", "máximo 300", "R$100"
      "entre 50 e 100" → uses upper bound
    """
    # "ate X" / "até X" / "maximo X" / "no maximo X"
    patterns = [
        r"at[eé]\s+r?\$?\s*(\d+(?:[.,]\d+)?)",
        r"m[aá]ximo\s+(?:de\s+)?r?\$?\s*(\d+(?:[.,]\d+)?)",
        r"no m[aá]ximo\s+r?\$?\s*(\d+(?:[.,]\d+)?)",
        r"por\s+r?\$?\s*(\d+(?:[.,]\d+)?)\s*reais?",
        r"r?\$\s*(\d+(?:[.,]\d+)?)",
        r"(\d+)\s*reais",
        r"at[eé]\s+(\d+)\b",
    ]
    for pat in patterns:
        m = re.search(pat, text_norm)
        if m:
            try:
                val = float(m.group(1).replace(",", "."))
                if 1 <= val <= 100000:
                    return val, 0.15
            except ValueError:
                continue

    # "entre X e Y" → upper bound
    m = re.search(r"entre\s+(\d+)\s+e\s+(\d+)", text_norm)
    if m:
        try:
            upper = float(m.group(2))
            if 1 <= upper <= 100000:
                return upper, 0.12
        except ValueError:
            pass

    return None, 0.0


def extract_region(text_norm: str, text_raw: str) -> tuple[str, float]:
    """
    Extract Brazilian state.
    Returns (UF, confidence_boost).
    """
    # UF abbreviations in uppercase (from raw text)
    for m in re.finditer(r"\b([A-Z]{2})\b", text_raw):
        uf = m.group(1)
        if uf in _VALID_UFS:
            return uf, 0.10

    # State names (normalized text)
    for name, uf in _STATE_NAMES.items():
        if name in text_norm:
            return uf, 0.10

    return "SP", 0.0  # default (no boost)


def extract_categories(text_norm: str) -> tuple[list[str], float, list[str]]:
    """
    Extract catalog categories from keywords.
    Returns (unique_categories, confidence_boost, matched_keywords).
    """
    categories: list[str] = []
    matched: list[str] = []
    seen: set[str] = set()

    for keywords, cats in _CATEGORY_KEYWORDS:
        for kw in keywords:
            if kw in text_norm:
                matched.append(kw)
                for cat in cats:
                    if cat not in seen:
                        seen.add(cat)
                        categories.append(cat)
                break  # one match per group is enough

    # Confidence grows with number of distinct matches (capped)
    # Single category match is already a strong signal for a local decision —
    # give it enough confidence to land in the MED band (>= 0.25).
    n = len(matched)
    if n == 0:
        return [], 0.0, []
    if n == 1:
        return categories[:4], 0.28, matched
    if n == 2:
        return categories[:5], 0.38, matched
    return categories[:6], 0.45, matched


def extract_occasion(text_norm: str) -> tuple[str | None, float]:
    """Extract gift occasion."""
    for occasion, keywords in _OCCASION_KEYWORDS.items():
        for kw in keywords:
            if kw in text_norm:
                return occasion, 0.08
    return None, 0.0


def extract_negations(text_norm: str) -> list[str]:
    """
    Find negative constraints ("sem perfume", "não quero roupa").
    Returns list of negated terms.
    """
    negations: list[str] = []
    for pat in _NEGATION_PATTERNS:
        for m in re.finditer(pat + r"\s*([a-z]+)", text_norm):
            term = m.group(1) if m.lastindex else None
            if term and len(term) > 2:
                negations.append(term)
    return negations


def extract_query(text_norm: str, matched_keywords: list[str]) -> str:
    """
    Build a cleaner search query from user text.
    Removes stopwords, demographic fillers, and budget markers.
    Keeps category keywords.
    """
    # Remove budget patterns
    cleaned = re.sub(r"(at[eé]|maximo|no maximo)\s+r?\$?\s*\d+(?:[.,]\d+)?\s*(reais?)?",
                     " ", text_norm)
    cleaned = re.sub(r"r?\$\s*\d+(?:[.,]\d+)?", " ", cleaned)
    # Remove age
    cleaned = re.sub(r"\d+\s*an(?:o|inho)s?", " ", cleaned)
    cleaned = re.sub(r"\d+\s*mes(?:es)?", " ", cleaned)
    # Remove generic fillers
    fillers = [
        "quero", "queria", "gostaria", "preciso", "procuro", "busco",
        "comprar", "presente para", "presente pra", "presente", "dar",
        "minha", "meu", "meus", "minhas", "um", "uma", "uns", "umas",
        "de", "da", "do", "das", "dos", "com", "para", "pra",
        "por favor", "vlad", "ajuda", "me ajuda",
    ]
    for f in fillers:
        cleaned = re.sub(r"\b" + re.escape(f) + r"\b", " ", cleaned)

    # Collapse whitespace
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


# ═══════════════════════════════════════════════════════════════════
#  Main orchestrator
# ═══════════════════════════════════════════════════════════════════


def extract_intent(text: str) -> ExtractedIntent:
    """
    Run all extractors and build a structured intent with confidence score.

    Confidence interpretation:
      >= 0.50 — HIGH: safe to skip LLM entirely
      0.25-0.49 — MEDIUM: local works but LLM could help on ambiguous cases
       < 0.25 — LOW: local failed, escalate to LLM if enabled
    """
    if not text or not text.strip():
        return ExtractedIntent(confidence=0.0)

    text_raw = text.strip()
    text_norm = normalize_text(text_raw)

    intent = ExtractedIntent()
    signals: list[str] = []
    confidence = 0.0

    # Age
    age, age_boost = extract_age(text_norm)
    if age is not None:
        intent.age = age
        confidence += age_boost
        signals.append(f"age={age} (+{age_boost:.2f})")

    # Sex + recipient
    sex, sex_boost, recipient = extract_sex(text_norm)
    if sex:
        intent.sex = sex
        intent.recipient = recipient
        confidence += sex_boost
        signals.append(f"sex={sex} recipient={recipient} (+{sex_boost:.2f})")

    # Budget
    price_max, budget_boost = extract_budget(text_norm)
    if price_max is not None:
        intent.price_max = price_max
        confidence += budget_boost
        signals.append(f"price_max={price_max} (+{budget_boost:.2f})")

    # Region
    region, region_boost = extract_region(text_norm, text_raw)
    intent.region = region
    if region_boost > 0:
        confidence += region_boost
        signals.append(f"region={region} (+{region_boost:.2f})")

    # Categories (most important signal)
    categories, cat_boost, matched_kw = extract_categories(text_norm)
    intent.categories = categories
    intent.category = categories[0] if categories else None
    if cat_boost > 0:
        confidence += cat_boost
        signals.append(
            f"categories={categories[:3]} kw={matched_kw[:3]} (+{cat_boost:.2f})"
        )

    # Occasion
    occasion, occ_boost = extract_occasion(text_norm)
    if occasion:
        intent.occasion = occasion
        confidence += occ_boost
        signals.append(f"occasion={occasion} (+{occ_boost:.2f})")

    # Negations
    intent.negations = extract_negations(text_norm)
    if intent.negations:
        signals.append(f"negations={intent.negations}")

    # Build cleaner query
    intent.query = extract_query(text_norm, matched_kw)
    if intent.query:
        signals.append(f"query='{intent.query[:40]}'")

    # Age-based category inference (child override)
    if intent.age is not None and intent.age <= 12 and not intent.categories:
        # No category keyword but explicit child age → default to toys
        intent.categories = ["Brinquedos", "Infantil"]
        intent.category = "Brinquedos"
        confidence += 0.10
        signals.append("inferred child categories (+0.10)")

    # Cap confidence at 1.0
    intent.confidence = min(round(confidence, 3), 1.0)
    intent.signals = signals

    return intent


# ═══════════════════════════════════════════════════════════════════
#  Public helpers
# ═══════════════════════════════════════════════════════════════════


def intent_to_profile(intent: ExtractedIntent) -> dict[str, Any]:
    """
    Convert ExtractedIntent to the legacy profile dict format used by
    downstream code (api_chat.py expects this shape).
    """
    return {
        "age": intent.age or 25,
        "sex": intent.sex or "M",
        "region": intent.region,
        "query": intent.query,
        "category": intent.category,
        "price_max": intent.price_max,
        "occasion": intent.occasion,
        "recipient": intent.recipient,
        "_confidence": intent.confidence,
        "_source": "local",
    }
