"""Seed / data-layer checks. Run: python tests/test_seed.py  (or: pytest)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import db  # noqa: E402


def test_counts_are_seeded():
    conn = db.get_conn()
    assert conn.execute("SELECT COUNT(*) FROM companies").fetchone()[0] > 100
    assert conn.execute("SELECT COUNT(*) FROM contacts").fetchone()[0] > 1000
    assert conn.execute("SELECT COUNT(*) FROM funding").fetchone()[0] > 50
    conn.close()


def test_encoding_cleaned():
    """No U+FFFD replacement chars should survive the seed cleanup."""
    conn = db.get_conn()
    bad = conn.execute(
        "SELECT COUNT(*) FROM contacts WHERE snippet LIKE '%'||char(65533)||'%'"
    ).fetchone()[0]
    conn.close()
    assert bad == 0


def test_funding_has_amounts_and_dates():
    conn = db.get_conn()
    assert conn.execute("SELECT COUNT(*) FROM funding WHERE funding_amount_usd > 0").fetchone()[0] > 0
    assert conn.execute("SELECT COUNT(*) FROM funding WHERE date IS NOT NULL").fetchone()[0] > 0
    conn.close()


def test_contacts_have_linkedin_urls():
    conn = db.get_conn()
    n = conn.execute("SELECT COUNT(*) FROM contacts WHERE linkedin_url LIKE 'http%'").fetchone()[0]
    conn.close()
    assert n > 100


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} seed checks passed.")
