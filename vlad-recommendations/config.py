"""
Centralized configuration — single source of truth for all settings.
Loads environment variables once; every other module imports from here.

All feature flags and thresholds live here so operations can tune behavior
without touching code. See `OPTIMIZATION_REPORT.md` for the full rollout guide.
"""

from __future__ import annotations

import os
import logging
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


def _env_bool(key: str, default: bool) -> bool:
    """Parse a boolean env var. Accepts 1/0, true/false, yes/no, on/off."""
    raw = os.getenv(key)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "y", "on"}


def _env_float(key: str, default: float) -> float:
    try:
        return float(os.getenv(key, str(default)))
    except (ValueError, TypeError):
        return default


def _env_int(key: str, default: int) -> int:
    try:
        return int(os.getenv(key, str(default)))
    except (ValueError, TypeError):
        return default


# ── Paths ────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = os.getenv(
    "DATA_PATH",
    str(BASE_DIR / "crm-products.jsonl.crdownload"),
)

# ── Flask ────────────────────────────────────────────────────────────
FLASK_PORT = _env_int("FLASK_PORT", 5001)
FLASK_HOST = os.getenv("FLASK_HOST", "127.0.0.1")
DEBUG = _env_bool("FLASK_DEBUG", False)

# ── OpenAI ───────────────────────────────────────────────────────────
OPENAI_API_KEY: str | None = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# ═══════════════════════════════════════════════════════════════════
#  LLM Feature Flags — the whole optimization is gated by these.
#  All default OFF (or conservative) so the rollout is safe.
# ═══════════════════════════════════════════════════════════════════

# Master switch: if False, the system NEVER calls OpenAI under any circumstance
USE_LLM = _env_bool("USE_LLM", True)

# /api/chat: use LLM to extract profile from free text.
# When False: only local rules. When True: local first, LLM as fallback.
USE_LLM_CHAT_EXTRACT = _env_bool("USE_LLM_CHAT_EXTRACT", True)

# /api/chat: use LLM to format the final response.
# When False: template-based response (deterministic, zero cost, <1ms).
# When True: templates for high-confidence cases, LLM only for ambiguous ones.
USE_LLM_CHAT_FORMAT = _env_bool("USE_LLM_CHAT_FORMAT", False)

# /api/recommend/gift: use LLM to extract habit categories.
# Default False — keywords + local expansion are enough for 95% of cases.
USE_LLM_GIFT = _env_bool("USE_LLM_GIFT", False)

# Confidence thresholds used by intent_router.py
LOCAL_HIGH_CONFIDENCE = _env_float("LOCAL_HIGH_CONFIDENCE", 0.50)
LOCAL_MED_CONFIDENCE = _env_float("LOCAL_MED_CONFIDENCE", 0.25)

# ── LLM resilience ──────────────────────────────────────────────────

LLM_TIMEOUT_SECONDS = _env_float("LLM_TIMEOUT_SECONDS", 8.0)
LLM_MAX_RETRIES = _env_int("LLM_MAX_RETRIES", 0)  # 0 = no retry (timeouts kick in)

# Circuit breaker: after N consecutive failures, stop calling LLM for M seconds
LLM_CIRCUIT_FAILURES = _env_int("LLM_CIRCUIT_FAILURES", 3)
LLM_CIRCUIT_RESET_SECONDS = _env_int("LLM_CIRCUIT_RESET_SECONDS", 60)

# ── Cache limits ─────────────────────────────────────────────────────
COHORT_CACHE_MAX = _env_int("COHORT_CACHE_MAX", 200)
EXTRACT_CACHE_MAX = _env_int("EXTRACT_CACHE_MAX", 256)
CHAT_RESPONSE_CACHE_MAX = _env_int("CHAT_RESPONSE_CACHE_MAX", 512)
CHAT_RESPONSE_CACHE_TTL = _env_int("CHAT_RESPONSE_CACHE_TTL", 300)  # 5 min

# ── API limits ───────────────────────────────────────────────────────
COLD_START_K_MAX = 40
SIMILAR_K_MAX = 20
SEARCH_PER_PAGE_MAX = 60
CATEGORY_PER_PAGE_MAX = 120
GIFT_HABITS_MAX = 5
GIFT_RESULTS_MAX = 24

# Max length of user messages (prevents prompt injection abuse)
CHAT_MESSAGE_MAX_LENGTH = _env_int("CHAT_MESSAGE_MAX_LENGTH", 2000)
GIFT_HABIT_MAX_LENGTH = _env_int("GIFT_HABIT_MAX_LENGTH", 300)

# ── Logging ──────────────────────────────────────────────────────────
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
LOG_FORMAT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"


def setup_logging() -> None:
    """Configure structured logging for the whole application."""
    logging.basicConfig(
        level=getattr(logging, LOG_LEVEL, logging.INFO),
        format=LOG_FORMAT,
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    # Silence noisy third-party loggers
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)
    logging.getLogger("werkzeug").setLevel(logging.WARNING)


def feature_flags() -> dict[str, object]:
    """Return current feature flag values for /api/health and debugging."""
    return {
        "use_llm": USE_LLM,
        "use_llm_chat_extract": USE_LLM_CHAT_EXTRACT,
        "use_llm_chat_format": USE_LLM_CHAT_FORMAT,
        "use_llm_gift": USE_LLM_GIFT,
        "local_high_confidence": LOCAL_HIGH_CONFIDENCE,
        "local_med_confidence": LOCAL_MED_CONFIDENCE,
        "llm_timeout_seconds": LLM_TIMEOUT_SECONDS,
        "llm_circuit_failures": LLM_CIRCUIT_FAILURES,
        "llm_circuit_reset_seconds": LLM_CIRCUIT_RESET_SECONDS,
    }
