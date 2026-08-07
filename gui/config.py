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

# Humanized model names for the chrome (self.model keeps the raw id for the API).
MODEL_LABELS = {
    "nvidia/nemotron-3-super-120b-a12b:free": "Nemotron 3 Super",
    "nvidia/nemotron-3-ultra-550b-a55b:free": "Nemotron 3 Ultra",
    "poolside/laguna-s-2.1:free": "Laguna S 2.1",
    "google/gemma-4-31b-it:free": "Gemma 4 31B",
    "openai/gpt-oss-20b:free": "GPT-OSS 20B",
}


def model_label(mid):
    """A short, human name for a model id — e.g. 'Nemotron 3 Super · free'."""
    base = MODEL_LABELS.get(mid)
    if base is None:  # graceful fallback for any unknown id
        base = mid.split("/")[-1].split(":")[0].replace("-", " ").title()
    return f"{base} · free" if mid.endswith(":free") else base


# Empty-state starter prompts — each teaches a capability by example.
SUGGESTIONS = [
    {"title": "Build something",
     "prompt": "Create a small command-line to-do app in this folder — add, list, "
               "and complete tasks, saved to a JSON file. Then show me how to run it."},
    {"title": "Explain this code",
     "prompt": "Read the files in this folder and explain what the project does, how "
               "it's structured, and where I'd start if I wanted to change its behaviour."},
    {"title": "Find and fix a bug",
     "prompt": "Run the tests in this project. If any fail, find the root cause, fix it, "
               "and re-run to confirm everything passes."},
]

# Nemotron's window is ~262K; used for the context gauge (approximate).
CONTEXT_WINDOW = 262_144
COMPACT_BUDGET_TOKENS = 120_000

# Type: a deliberate, per-OS font stack rather than the generic "sans-serif".
# Inter if the user has it, then Windows 11's Segoe UI Variable, then graceful
# fallbacks — so the crafted look degrades cleanly on any machine.
FONT_CSS = ('"Inter", "Segoe UI Variable Text", "Segoe UI", '
            '"Helvetica Neue", Arial, sans-serif')
UI_FAMILIES = ["Inter", "Segoe UI Variable Text", "Segoe UI", "Helvetica Neue", "Arial"]
MONO_CSS = '"Cascadia Code", "Cascadia Mono", "JetBrains Mono", "Consolas", monospace'
MONO_FAMILIES = ["Cascadia Code", "Cascadia Mono", "JetBrains Mono", "Consolas"]
FONT_FAMILY = "sans-serif"  # kept for back-compat; QSS uses FONT_CSS
FONT_SIZE = 11

APP_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(os.environ.get("APPDATA", APP_ROOT), "AceStudio")
DB_PATH = os.path.join(DATA_DIR, "acestudio.db")
SETTINGS_PATH = os.path.join(DATA_DIR, "settings.json")
