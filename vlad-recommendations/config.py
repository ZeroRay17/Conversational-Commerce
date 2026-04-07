"""
Centralized configuration — single source of truth for all settings.
Loads environment variables once; every other module imports from here.
"""

from __future__ import annotations

import os
import logging
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ── Paths ────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = os.getenv(
    "DATA_PATH",
    str(BASE_DIR / "crm-products.jsonl.crdownload"),
)

# ── Flask ────────────────────────────────────────────────────────────
FLASK_PORT = int(os.getenv("FLASK_PORT", "5001"))
FLASK_HOST = os.getenv("FLASK_HOST", "127.0.0.1")
DEBUG = os.getenv("FLASK_DEBUG", "0") == "1"

# ── OpenAI ───────────────────────────────────────────────────────────
OPENAI_API_KEY: str | None = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# ── Cache limits ─────────────────────────────────────────────────────
COHORT_CACHE_MAX = int(os.getenv("COHORT_CACHE_MAX", "200"))
EXTRACT_CACHE_MAX = int(os.getenv("EXTRACT_CACHE_MAX", "256"))

# ── API limits ───────────────────────────────────────────────────────
COLD_START_K_MAX = 40
SIMILAR_K_MAX = 20
SEARCH_PER_PAGE_MAX = 60
CATEGORY_PER_PAGE_MAX = 120
GIFT_HABITS_MAX = 5
GIFT_RESULTS_MAX = 24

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
