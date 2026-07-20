"""Seed the SQLite database from the source spreadsheets.

Usage:
    python seed.py                       # recent funding (~120d) + full tracker
    python seed.py --all                 # ALL funding history, not just recent
    python seed.py --days 90             # custom recency window for funding
    python seed.py --funding other.xlsx  # seed funding from a different sheet

Re-running is safe: it clears and reloads funding / companies / contacts,
but never touches your outreach drafts or settings.
"""
import argparse
import html
import re
from datetime import datetime, date, timedelta

import openpyxl

import config
from db import get_conn, init_db

# --- text cleanup -----------------------------------------------------------

_MOJIBAKE = {
    "â€™": "'", "â€˜": "'",
    "â€œ": '"', "â€": '"',
    "â€“": "-", "â€”": "-",
    "â€¦": "...", "Â": "",
}


def clean(v):
    """Normalize a cell value to a trimmed string (or None)."""
    if v is None:
        return None
    s = str(v).strip()
    if not s:
        return None
    s = html.unescape(s)                 # &amp; -> &
    s = s.replace("�", "-")         # mangled separator glyph
    for bad, good in _MOJIBAKE.items():
        s = s.replace(bad, good)
    s = re.sub(r"\s+", " ", s).strip()
    return s or None


def to_float(v):
    if v is None:
        return None
    try:
        return float(str(v).replace(",", "").replace("$", "").strip())
    except (ValueError, TypeError):
        return None


def to_date_str(v):
    if v is None:
        return None
    if isinstance(v, (datetime, date)):
        return v.strftime("%Y-%m-%d")
    return str(v)[:10]


def parse_date(s):
    if not s:
        return None
    try:
        return datetime.strptime(s[:10], "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def header_map(ws):
    """Map header label -> column index from row 1."""
    first = next(ws.iter_rows(min_row=1, max_row=1, values_only=True))
    hm = {}
    for i, cell in enumerate(first):
        h = clean(cell)
        if h:
            hm[h] = i
    return hm


def g(row, hm, name):
    i = hm.get(name)
    if i is None or i >= len(row):
        return None
    return clean(row[i])


# --- seeders ----------------------------------------------------------------

def seed_funding(conn, path, recent_days=120, load_all=False):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb["Funding Deals"] if "Funding Deals" in wb.sheetnames else wb.worksheets[0]
    hm = header_map(ws)

    rows = list(ws.iter_rows(min_row=2, values_only=True))
    wb.close()

    # Determine recency cutoff from the newest date in the sheet.
    cutoff = None
    if not load_all:
        dates = [parse_date(to_date_str(g(r, hm, "date"))) for r in rows]
        dates = [d for d in dates if d]
        if dates:
            cutoff = max(dates) - timedelta(days=recent_days)

    conn.execute("DELETE FROM funding")
    inserted = 0
    for r in rows:
        dstr = to_date_str(g(r, hm, "date"))
        d = parse_date(dstr)
        if cutoff and (d is None or d < cutoff):
            continue
        conn.execute(
            """INSERT INTO funding
               (company_name, funding_amount_usd, funding_stage, investors,
                lead_investor, sector, sub_sector, city, date, founders,
                description, founded_year, website, company_total_funding_usd,
                funding_round_count, linkedin, twitter)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                g(r, hm, "company_name"),
                to_float(g(r, hm, "funding_amount_usd")),
                g(r, hm, "funding_stage"),
                g(r, hm, "investors"),
                g(r, hm, "lead_investor"),
                g(r, hm, "sector"),
                g(r, hm, "sub_sector"),
                g(r, hm, "city"),
                dstr,
                g(r, hm, "founders"),
                g(r, hm, "description"),
                g(r, hm, "founded_year"),
                g(r, hm, "website"),
                to_float(g(r, hm, "company_total_funding_usd")),
                g(r, hm, "funding_round_count"),
                g(r, hm, "linkedin"),
                g(r, hm, "twitter"),
            ),
        )
        inserted += 1
    conn.commit()
    if cutoff:
        print(f"  funding: {inserted} deals since {cutoff.isoformat()} (last {recent_days}d)")
    else:
        print(f"  funding: {inserted} deals (all history)")
    return inserted


def seed_companies(conn, path):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    if "Tracker" not in wb.sheetnames:
        wb.close()
        print("  companies: no 'Tracker' sheet, skipped")
        return 0
    ws = wb["Tracker"]
    hm = header_map(ws)
    rows = list(ws.iter_rows(min_row=2, values_only=True))
    wb.close()

    conn.execute("DELETE FROM companies")
    inserted = 0
    for r in rows:
        name = g(r, hm, "Company")
        if not name:
            continue
        conn.execute(
            """INSERT INTO companies
               (name, category, why_qualifies, domain, priority_tier,
                status, date_applied, contact_referral, notes, source)
               VALUES (?,?,?,?,?,?,?,?,?, 'tracker')""",
            (
                name,
                g(r, hm, "Category"),
                g(r, hm, "Why It Qualifies"),
                g(r, hm, "Domain"),
                g(r, hm, "Priority Tier"),
                g(r, hm, "Status") or "Not Applied",
                g(r, hm, "Date Applied"),
                g(r, hm, "Contact / Referral"),
                g(r, hm, "Notes"),
            ),
        )
        inserted += 1
    conn.commit()
    print(f"  companies: {inserted}")
    return inserted


def seed_contacts(conn, path):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    if "Contacts" not in wb.sheetnames:
        wb.close()
        print("  contacts: no 'Contacts' sheet, skipped")
        return 0
    ws = wb["Contacts"]
    hm = header_map(ws)
    rows = list(ws.iter_rows(min_row=2, values_only=True))
    wb.close()

    conn.execute("DELETE FROM contacts")
    inserted = 0
    for r in rows:
        name = g(r, hm, "person_name")
        url = g(r, hm, "linkedin_url")
        if not name and not url:
            continue
        conn.execute(
            """INSERT INTO contacts
               (company_name, person_name, role_title, linkedin_url,
                snippet, source, found_date)
               VALUES (?,?,?,?,?, 'tracker', ?)""",
            (
                g(r, hm, "company"),
                name,
                g(r, hm, "role_title"),
                url,
                g(r, hm, "snippet"),
                g(r, hm, "found_date"),
            ),
        )
        inserted += 1
    conn.commit()
    print(f"  contacts: {inserted}")
    return inserted


def main():
    ap = argparse.ArgumentParser(description="Seed the tracker database from spreadsheets.")
    ap.add_argument("--all", action="store_true", help="Load all funding history, not just recent.")
    ap.add_argument("--days", type=int, default=config.FUNDING_RECENT_DAYS, help="Recency window (days) for funding.")
    ap.add_argument("--funding", default=str(config.FUNDING_XLSX), help="Path to the funding xlsx.")
    ap.add_argument("--tracker", default=str(config.TRACKER_XLSX), help="Path to the tracker xlsx.")
    args = ap.parse_args()

    init_db()
    conn = get_conn()
    print("Seeding database...")
    try:
        seed_funding(conn, args.funding, recent_days=args.days, load_all=args.all)
    except FileNotFoundError:
        print(f"  funding: file not found ({args.funding}), skipped")
    try:
        seed_companies(conn, args.tracker)
        seed_contacts(conn, args.tracker)
    except FileNotFoundError:
        print(f"  tracker: file not found ({args.tracker}), skipped")
    conn.close()
    print("Done.")


if __name__ == "__main__":
    main()
