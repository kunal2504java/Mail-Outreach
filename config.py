"""Central configuration. Loads secrets from .env (never exposed to the browser)."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# --- Storage ---
DB_PATH = BASE_DIR / "tracker.db"

# --- Source spreadsheets (default to project root where they already live) ---
FUNDING_XLSX = BASE_DIR / "india_vc_funding_2026-07-08_full.xlsx"
TRACKER_XLSX = BASE_DIR / "APM-Product-Intern-Tracker.xlsx"

# --- Secrets / API config ---
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-5").strip()
APIFY_TOKEN = os.getenv("APIFY_TOKEN", "").strip()
APIFY_LINKEDIN_ACTOR = os.getenv("APIFY_LINKEDIN_ACTOR", "harvestapi/linkedin-profile-scraper").strip()

# --- Behaviour ---
MOCK_MODE = os.getenv("MOCK_MODE", "1").strip().lower() in ("1", "true", "yes", "on")
FUNDING_RECENT_DAYS = int(os.getenv("FUNDING_RECENT_DAYS", "120"))
PORT = int(os.getenv("PORT", "5000"))


def has_anthropic() -> bool:
    return bool(ANTHROPIC_API_KEY) and not ANTHROPIC_API_KEY.startswith("sk-ant-...")


def has_apify() -> bool:
    return bool(APIFY_TOKEN) and not APIFY_TOKEN.startswith("apify_api_...")
