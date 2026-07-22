"""Central configuration. Loads secrets from .env (never exposed to the browser)."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# --- Storage ---
# Local dev uses a SQLite file. Set DATABASE_URL (e.g. a Supabase Postgres
# connection string) to switch to Postgres so data persists in the cloud.
DB_PATH = BASE_DIR / "tracker.db"
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
DB_BACKEND = "pg" if DATABASE_URL else "sqlite"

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

# --- Auth / sessions (only enforced when APP_PASSWORD is set — e.g. in prod) ---
APP_PASSWORD = os.getenv("APP_PASSWORD", "").strip()
AUTH_ENABLED = bool(APP_PASSWORD)
SECRET_KEY = os.getenv("SECRET_KEY", "").strip() or "dev-insecure-change-me"


def has_anthropic() -> bool:
    return bool(ANTHROPIC_API_KEY) and not ANTHROPIC_API_KEY.startswith("sk-ant-...")


def has_apify() -> bool:
    return bool(APIFY_TOKEN) and not APIFY_TOKEN.startswith("apify_api_...")
