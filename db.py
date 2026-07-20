"""SQLite storage: schema + connection helpers."""
import sqlite3

from config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS funding (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_name TEXT,
    funding_amount_usd REAL,
    funding_stage TEXT,
    investors TEXT,
    lead_investor TEXT,
    sector TEXT,
    sub_sector TEXT,
    city TEXT,
    date TEXT,
    founders TEXT,
    description TEXT,
    founded_year TEXT,
    website TEXT,
    company_total_funding_usd REAL,
    funding_round_count TEXT,
    linkedin TEXT,
    twitter TEXT,
    in_pipeline INTEGER DEFAULT 0,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS companies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    category TEXT,
    why_qualifies TEXT,
    domain TEXT,
    priority_tier TEXT,
    status TEXT DEFAULT 'Not Applied',
    date_applied TEXT,
    contact_referral TEXT,
    notes TEXT,
    source TEXT DEFAULT 'tracker',
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS contacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_name TEXT,
    person_name TEXT,
    role_title TEXT,
    linkedin_url TEXT,
    snippet TEXT,
    source TEXT,
    found_date TEXT,
    cached_profile_json TEXT,
    cached_at TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS outreach (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    contact_id INTEGER,
    company_name TEXT,
    person_name TEXT,
    channel TEXT,              -- email | dm_note | dm_message
    length TEXT,               -- short | long
    subject TEXT,
    body TEXT,
    framework TEXT,
    status TEXT DEFAULT 'draft',   -- draft | sent | replied | no_reply | bounced
    sent_at TEXT,
    follow_up_at TEXT,
    notes TEXT,
    model TEXT,
    created_at TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (contact_id) REFERENCES contacts(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
);

CREATE INDEX IF NOT EXISTS idx_contacts_company ON contacts(company_name);
CREATE INDEX IF NOT EXISTS idx_funding_date ON funding(date);
CREATE INDEX IF NOT EXISTS idx_outreach_status ON outreach(status);
"""


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_conn()
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()


def get_setting(conn, key, default=None):
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(conn, key, value):
    conn.execute(
        "INSERT INTO settings(key, value) VALUES(?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )
    conn.commit()


if __name__ == "__main__":
    init_db()
    print(f"Initialized database at {DB_PATH}")
