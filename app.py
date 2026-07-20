"""Cold Outreach Cockpit — Flask backend.

Serves the static UI and proxies data + Claude + Apify. Keys stay server-side.
"""
import json

from flask import Flask, jsonify, request, send_from_directory

import config
import db
import linkedin
import llm

app = Flask(__name__, static_folder="static", static_url_path="")

db.init_db()


# --- helpers ---------------------------------------------------------------

def dicts(rows):
    return [dict(r) for r in rows]


def body():
    return request.get_json(force=True, silent=True) or {}


def load_settings(conn):
    rows = conn.execute("SELECT key, value FROM settings").fetchall()
    return {r["key"]: r["value"] for r in rows}


def update_row(conn, table, row_id, data, allowed):
    fields = [(k, v) for k, v in data.items() if k in allowed]
    if not fields:
        return 0
    sets = ", ".join(f"{k} = ?" for k, _ in fields)
    params = [v for _, v in fields] + [row_id]
    cur = conn.execute(f"UPDATE {table} SET {sets} WHERE id = ?", params)
    conn.commit()
    return cur.rowcount


# --- static ----------------------------------------------------------------

@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


# --- status / meta ---------------------------------------------------------

@app.get("/api/status")
def status():
    return jsonify({
        "mock_mode": config.MOCK_MODE,
        "has_anthropic": config.has_anthropic(),
        "has_apify": config.has_apify(),
        "model": config.CLAUDE_MODEL,
        "actor": config.APIFY_LINKEDIN_ACTOR,
    })


@app.get("/api/meta")
def meta():
    conn = db.get_conn()

    def distinct(sql):
        return [r[0] for r in conn.execute(sql).fetchall() if r[0]]

    out = {
        "stages": distinct("SELECT DISTINCT funding_stage FROM funding ORDER BY funding_stage"),
        "sectors": distinct("SELECT DISTINCT sector FROM funding WHERE sector IS NOT NULL ORDER BY sector"),
        "tiers": distinct("SELECT DISTINCT priority_tier FROM companies ORDER BY priority_tier"),
        "statuses": distinct("SELECT DISTINCT status FROM companies ORDER BY status"),
        "counts": {
            "funding": conn.execute("SELECT COUNT(*) FROM funding").fetchone()[0],
            "companies": conn.execute("SELECT COUNT(*) FROM companies").fetchone()[0],
            "contacts": conn.execute("SELECT COUNT(*) FROM contacts").fetchone()[0],
            "outreach": conn.execute("SELECT COUNT(*) FROM outreach").fetchone()[0],
        },
        "settings": load_settings(conn),
    }
    conn.close()
    return jsonify(out)


# --- funding ---------------------------------------------------------------

@app.get("/api/funding")
def funding():
    q = request.args
    where, params = [], []
    if q.get("search"):
        s = f"%{q['search'].strip()}%"
        where.append("(company_name LIKE ? OR sector LIKE ? OR investors LIKE ? OR city LIKE ? OR description LIKE ?)")
        params += [s, s, s, s, s]
    if q.get("stage"):
        where.append("funding_stage = ?"); params.append(q["stage"])
    if q.get("sector"):
        where.append("sector LIKE ?"); params.append(f"%{q['sector']}%")
    if q.get("city"):
        where.append("city LIKE ?"); params.append(f"%{q['city']}%")
    if q.get("min_amount"):
        try:
            where.append("funding_amount_usd >= ?"); params.append(float(q["min_amount"]))
        except ValueError:
            pass
    sql = "SELECT * FROM funding"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY date DESC, id DESC"
    limit = min(int(q.get("limit", 300)), 2000)
    offset = int(q.get("offset", 0))
    sql += f" LIMIT {limit} OFFSET {offset}"
    conn = db.get_conn()
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return jsonify(dicts(rows))


# --- companies (pipeline) --------------------------------------------------

@app.get("/api/companies")
def companies():
    q = request.args
    where, params = [], []
    if q.get("search"):
        s = f"%{q['search'].strip()}%"
        where.append("(name LIKE ? OR category LIKE ? OR notes LIKE ?)")
        params += [s, s, s]
    if q.get("tier"):
        where.append("priority_tier = ?"); params.append(q["tier"])
    if q.get("status"):
        where.append("status = ?"); params.append(q["status"])
    sql = "SELECT * FROM companies"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY (priority_tier IS NULL), priority_tier, name"
    conn = db.get_conn()
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return jsonify(dicts(rows))


@app.post("/api/companies")
def add_company():
    d = body()
    if not d.get("name"):
        return jsonify({"error": "name is required"}), 400
    conn = db.get_conn()
    # avoid dupes by name
    existing = conn.execute("SELECT id FROM companies WHERE name = ?", (d["name"],)).fetchone()
    if existing:
        conn.close()
        return jsonify({"id": existing["id"], "duplicate": True})
    cur = conn.execute(
        """INSERT INTO companies (name, category, why_qualifies, domain, priority_tier, status, notes, source)
           VALUES (?,?,?,?,?,?,?,?)""",
        (d.get("name"), d.get("category"), d.get("why_qualifies"), d.get("domain"),
         d.get("priority_tier"), d.get("status") or "Not Applied", d.get("notes"),
         d.get("source") or "manual"),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return jsonify({"id": new_id})


@app.patch("/api/companies/<int:cid>")
def patch_company(cid):
    conn = db.get_conn()
    n = update_row(conn, "companies", cid, body(),
                   {"status", "notes", "date_applied", "priority_tier", "contact_referral", "category"})
    conn.close()
    return jsonify({"updated": n})


# --- contacts --------------------------------------------------------------

@app.get("/api/contacts")
def contacts():
    q = request.args
    where, params = [], []
    if q.get("search"):
        s = f"%{q['search'].strip()}%"
        where.append("(person_name LIKE ? OR role_title LIKE ? OR company_name LIKE ? OR snippet LIKE ?)")
        params += [s, s, s, s]
    if q.get("company"):
        where.append("company_name = ?"); params.append(q["company"])
    sql = "SELECT * FROM contacts"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY company_name, person_name"
    limit = min(int(q.get("limit", 200)), 3000)
    offset = int(q.get("offset", 0))
    sql += f" LIMIT {limit} OFFSET {offset}"
    conn = db.get_conn()
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return jsonify(dicts(rows))


@app.get("/api/contacts/<int:cid>")
def get_contact(cid):
    conn = db.get_conn()
    row = conn.execute("SELECT * FROM contacts WHERE id = ?", (cid,)).fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "not found"}), 404
    return jsonify(dict(row))


# --- LinkedIn fetch --------------------------------------------------------

@app.post("/api/linkedin/fetch")
def li_fetch():
    d = body()
    url = d.get("url")
    contact_id = d.get("contact_id")

    # Serve cached profile if we have one and caller didn't force refresh.
    if contact_id and not d.get("refresh"):
        conn = db.get_conn()
        row = conn.execute("SELECT cached_profile_json FROM contacts WHERE id = ?", (contact_id,)).fetchone()
        conn.close()
        if row and row["cached_profile_json"]:
            try:
                return jsonify({"profile": json.loads(row["cached_profile_json"]), "cached": True})
            except json.JSONDecodeError:
                pass

    try:
        prof, is_mock = linkedin.fetch_profile(url)
    except linkedin.LinkedInError as e:
        return jsonify({"error": str(e)}), 400

    if contact_id:
        conn = db.get_conn()
        conn.execute("UPDATE contacts SET cached_profile_json = ?, cached_at = datetime('now') WHERE id = ?",
                     (json.dumps(prof), contact_id))
        conn.commit()
        conn.close()
    return jsonify({"profile": prof, "mock": is_mock, "cached": False})


# --- generate --------------------------------------------------------------

@app.post("/api/generate")
def generate():
    ctx = body()
    conn = db.get_conn()
    settings = load_settings(conn)
    conn.close()
    try:
        out = llm.generate(ctx, settings)
    except llm.LLMError as e:
        return jsonify({"error": str(e)}), 502
    return jsonify(out)


# --- outreach (tracker) ----------------------------------------------------

@app.get("/api/outreach")
def outreach():
    q = request.args
    where, params = [], []
    if q.get("status"):
        where.append("status = ?"); params.append(q["status"])
    if q.get("search"):
        s = f"%{q['search'].strip()}%"
        where.append("(company_name LIKE ? OR person_name LIKE ? OR subject LIKE ?)")
        params += [s, s, s]
    sql = "SELECT * FROM outreach"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY created_at DESC, id DESC"
    conn = db.get_conn()
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return jsonify(dicts(rows))


@app.post("/api/outreach")
def add_outreach():
    d = body()
    conn = db.get_conn()
    cur = conn.execute(
        """INSERT INTO outreach
           (contact_id, company_name, person_name, channel, length, subject, body, framework,
            status, follow_up_at, notes, model)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (d.get("contact_id"), d.get("company_name"), d.get("person_name"), d.get("channel"),
         d.get("length"), d.get("subject"), d.get("body"), d.get("framework"),
         d.get("status") or "draft", d.get("follow_up_at"), d.get("notes"), d.get("model")),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return jsonify({"id": new_id})


@app.patch("/api/outreach/<int:oid>")
def patch_outreach(oid):
    d = body()
    conn = db.get_conn()
    # Marking 'sent' auto-stamps sent_at (unless the client supplied one).
    # Drop sent_at from the payload afterwards so update_row can't null it back out.
    if d.get("status") == "sent" and not d.get("sent_at"):
        conn.execute(
            "UPDATE outreach SET sent_at = datetime('now') WHERE id = ? AND (sent_at IS NULL OR sent_at = '')",
            (oid,),
        )
        conn.commit()
        d.pop("sent_at", None)
    n = update_row(conn, "outreach", oid, d,
                   {"status", "sent_at", "follow_up_at", "notes", "subject", "body"})
    conn.close()
    return jsonify({"updated": n})


@app.delete("/api/outreach/<int:oid>")
def delete_outreach(oid):
    conn = db.get_conn()
    conn.execute("DELETE FROM outreach WHERE id = ?", (oid,))
    conn.commit()
    conn.close()
    return jsonify({"deleted": True})


# --- settings --------------------------------------------------------------

@app.get("/api/settings")
def get_settings():
    conn = db.get_conn()
    s = load_settings(conn)
    conn.close()
    return jsonify(s)


@app.post("/api/settings")
def post_settings():
    d = body()
    conn = db.get_conn()
    for k, v in d.items():
        db.set_setting(conn, k, v)
    conn.close()
    return jsonify({"saved": True})


if __name__ == "__main__":
    print(f"\n  Cold Outreach Cockpit  ->  http://127.0.0.1:{config.PORT}")
    print(f"  mock_mode={config.MOCK_MODE}  model={config.CLAUDE_MODEL}\n")
    app.run(host="127.0.0.1", port=config.PORT, debug=False, threaded=True)
