"""Storage layer: SQLite locally, Postgres (e.g. Supabase) in the cloud.

The backend is chosen by config.DATABASE_URL:
  - set    -> Postgres via psycopg   (production / Supabase, data persists)
  - unset  -> SQLite file at DB_PATH (local dev, offline, tests)

App code is written once in the SQLite dialect ('?' params, datetime('now'),
case-insensitive LIKE). A thin connection wrapper translates those to Postgres
on the fly, so routes and seeders never care which backend they hit.
"""
import re

import config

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

# Postgres expression matching SQLite's datetime('now'): a 'YYYY-MM-DD HH:MM:SS'
# UTC string, so stored timestamps sort and read identically on both backends.
_PG_NOW = "to_char(now() AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS')"


def _pg(sql):
    """Translate a SQLite-dialect query to Postgres."""
    sql = sql.replace("?", "%s")
    sql = sql.replace("datetime('now')", _PG_NOW)
    sql = re.sub(r"\bLIKE\b", "ILIKE", sql)   # SQLite LIKE is case-insensitive
    return sql


def _pg_schema(sql):
    sql = sql.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY")
    sql = sql.replace("DEFAULT (datetime('now'))", f"DEFAULT ({_PG_NOW})")
    return sql


class Conn:
    """Uniform wrapper over a sqlite3 or psycopg connection.

    Exposes .execute()/.commit()/.close() and a .backend tag. For Postgres it
    rewrites the SQL dialect transparently; for SQLite it passes through.
    """

    def __init__(self, raw, backend):
        self._raw = raw
        self.backend = backend

    def execute(self, sql, params=None):
        if self.backend == "pg":
            sql = _pg(sql)
        if params is None:
            return self._raw.execute(sql)
        return self._raw.execute(sql, params)

    def commit(self):
        self._raw.commit()

    def close(self):
        self._raw.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def get_conn():
    if config.DB_BACKEND == "pg":
        import psycopg
        from psycopg.rows import dict_row
        raw = psycopg.connect(config.DATABASE_URL, row_factory=dict_row)
        raw.prepare_threshold = None   # play nice with pgbouncer/Supavisor poolers
        return Conn(raw, "pg")
    import sqlite3
    raw = sqlite3.connect(str(config.DB_PATH))
    raw.row_factory = sqlite3.Row
    raw.execute("PRAGMA foreign_keys = ON")
    return Conn(raw, "sqlite")


def init_db():
    conn = get_conn()
    if conn.backend == "pg":
        for stmt in _pg_schema(SCHEMA).split(";"):
            if stmt.strip():
                conn.execute(stmt)
    else:
        conn._raw.executescript(SCHEMA)
    conn.commit()
    conn.close()


def insert(conn, sql, params=()):
    """Run an INSERT and return the new row's id, on either backend."""
    if conn.backend == "pg":
        cur = conn.execute(sql.rstrip().rstrip(";") + " RETURNING id", params)
        new_id = cur.fetchone()["id"]
    else:
        new_id = conn.execute(sql, params).lastrowid
    conn.commit()
    return new_id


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
    print(f"Initialized {config.DB_BACKEND} database")
