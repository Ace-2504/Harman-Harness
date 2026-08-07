"""Ace Studio — configuration: brand, models, paths, type."""

import os

BRAND = "Ace Studio"
GREETING_TITLE = "Ace Studio"
GREETING_SUB = ("Point me at a folder and tell me what to build.\n"
                "I read, write, run, and verify — and ask before anything risky.")

# OpenRouter by default (Gemini not used in this app).
DEFAULT_MODEL = "nvidia/nemotron-3-super-120b-a12b:free"
MODELS = [
    "nvidia/nemotron-3-super-120b-a12b:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "poolside/laguna-s-2.1:free",
    "google/gemma-4-31b-it:free",
    "openai/gpt-oss-20b:free",
]

# Nemotron's window is ~262K; used for the context gauge (approximate).
CONTEXT_WINDOW = 262_144
COMPACT_BUDGET_TOKENS = 120_000

FONT_FAMILY = "sans-serif"
FONT_SIZE = 11

APP_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(os.environ.get("APPDATA", APP_ROOT), "AceStudio")
DB_PATH = os.path.join(DATA_DIR, "acestudio.db")
SETTINGS_PATH = os.path.join(DATA_DIR, "settings.json")
