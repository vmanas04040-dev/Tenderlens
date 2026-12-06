"""Central configuration for TenderLens AI providers, thresholds, and rules."""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

# Storage paths
CACHE_DIR = BASE_DIR / ".cache"
JOBS_DIR = BASE_DIR / "jobs"
CACHE_DIR.mkdir(parents=True, exist_ok=True)
JOBS_DIR.mkdir(parents=True, exist_ok=True)

# AI Provider chain order: tries each in sequence before falling back to regex baseline
PROVIDER_CHAIN = ["gemini", "groq", "openrouter", "regex"]

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip()

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "").strip()
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openrouter/free").strip()

ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:8000,https://tenderlens-3jap.onrender.com",
    ).split(",")
    if origin.strip()
]

# Scan detection thresholds (Final Implementation Plan)
SCAN_MIN_CHARS = 100
SCAN_IMAGE_AREA_RATIO = 0.65
SCAN_MIN_ALNUM_WORD_RATIO = 0.45
SCAN_RENDER_DPI = 200

# Excel quarantine sheet name keywords (case-insensitive)
QUARANTINE_SHEET_KEYWORDS = ("draft", "rev0", "rev 0", "superseded", "do not use", "obsolete", "old")

# Hard-rule CRITICAL floor: only consequence words trigger automatic CRITICAL upgrade
CRITICAL_CONSEQUENCE_WORDS = (
    "rejected",
    "disqualified",
    "non-responsive",
    "forfeited",
    "blacklisted",
    "liable to rejection",
    "debarred",
    "summarily rejected",
)

# Standard SI units for database-ready normalization
SI_UNIT_MAP = {
    "flow": "m3/h",
    "head": "m",
    "power": "kW",
    "pressure": "bar",
    "temperature": "degC",
}
