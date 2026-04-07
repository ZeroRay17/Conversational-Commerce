"""
Shared utilities — normalization, timing, and constants used across modules.
"""

from __future__ import annotations

import re
import time
import unicodedata

# ── Text normalization (single source of truth) ─────────────────────


def strip_accents(text: str) -> str:
    """Remove diacritics: cafe -> cafe, calcao -> calcao."""
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def normalize_text(text: str) -> str:
    """Lowercase + strip accents + collapse whitespace."""
    return re.sub(r"\s+", " ", strip_accents(text.lower())).strip()


def tokenize(text: str, stopwords: frozenset[str] = frozenset(),
             min_len: int = 2) -> list[str]:
    """Extract alphanumeric tokens, filtering stopwords and short tokens."""
    tokens = re.findall(r"[a-z0-9]+", normalize_text(text))
    return [t for t in tokens if len(t) >= min_len and t not in stopwords]


# ── Timing ───────────────────────────────────────────────────────────

def elapsed_ms(t0: float) -> float:
    """Milliseconds elapsed since t0, rounded to 2 decimals."""
    return round((time.perf_counter() - t0) * 1000, 2)


# ── Shared stopword sets ─────────────────────────────────────────────

STOPWORDS_PT = frozenset(
    "de da do das dos com para em no na nos nas por um uma e a o os as "
    "kit set c/ c pack pc peca unid und".split()
)

SEARCH_STOPWORDS = frozenset(
    "de da do das dos com para em no na nos nas por um uma uns umas "
    "e a o os as ao aos que se seu sua meu minha meus minhas "
    "quero gostaria preciso procuro busco estou ate reais anos "
    "quer voce ele ela isso essa esse ter ser "
    "algo alguma algum outras outros outro outra qualquer nenhum "
    "produto item coisa coisas varios varias todos toda tudo "
    "bom boa bons boas otimo otima melhor maior menor mais menos "
    "novo nova novos novas igual tipo como qual quais quanto quantos".split()
)

HABIT_STOPWORDS = frozenset(
    "de da do das dos com para em no na nos nas por um uma e a o os as "
    "que se seu sua meu minha meus minhas voce ele ela isso essa esse "
    "gosta gosto gostam adora adoro adoram ama amam curte curtir aprecia "
    "pratica praticar faz fazer vai adorar curtir muito sempre bastante "
    "frequentemente todo toda todos todas dia semana mes vezes quando "
    "onde como qual quais quanto tem tera tinha teria e eh esta estar foi "
    "ser bem super mega ultra novo nova tipo sao eh bastante pouco "
    "amigo amiga pessoa meu minha um uma o a".split()
)
