"""Cold Outreach Cockpit — Flask backend.

Serves the static UI and proxies data + Claude + Apify. Keys stay server-side.
"""
import hmac
import json
from datetime import timedelta

from flask import (Flask, Response, jsonify, redirect, request,
                   send_from_directory, session)

import config
import db
import linkedin
import llm

app = Flask(__name__, static_folder="static", static_url_path="")
app.secret_key = config.SECRET_KEY
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=config.AUTH_ENABLED,   # prod is served over HTTPS
    PERMANENT_SESSION_LIFETIME=timedelta(days=30),
)

db.init_db()


# --- auth ------------------------------------------------------------------
# A single shared-password gate, active only when APP_PASSWORD is set (prod).
# Local dev leaves it unset, so the app opens with no login.

_LOGIN_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Outreach Cockpit - sign in</title>
<style>
  :root { --pine:#0E6E59; --ink:#14201c; --paper:#f6f4ee; }
  * { box-sizing:border-box; }
  body { margin:0; min-height:100vh; display:grid; place-items:center;
         background:var(--paper); color:var(--ink);
         font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; }
  .card { width:min(360px,92vw); background:#fff; border:1px solid #e4e0d5;
          border-radius:14px; padding:32px 28px; box-shadow:0 8px 30px rgba(20,32,28,.08); }
  h1 { margin:0 0 4px; font-size:20px; color:var(--pine); }
  p.sub { margin:0 0 22px; color:#6b7069; font-size:13px; }
  label { display:block; font-size:12px; text-transform:uppercase; letter-spacing:.05em;
          color:#6b7069; margin-bottom:6px; }
  input { width:100%; padding:11px 12px; border:1px solid #d7d3c7; border-radius:9px; font-size:15px; }
  input:focus { outline:none; border-color:var(--pine); box-shadow:0 0 0 3px rgba(14,110,89,.12); }
  button { width:100%; margin-top:16px; padding:11px; border:0; border-radius:9px;
           background:var(--pine); color:#fff; font-size:15px; font-weight:600; cursor:pointer; }
  button:hover { background:#0b5a49; }
  .err { margin:14px 0 0; color:#b02a2a; font-size:13px; }
</style></head>
<body>
  <form class="card" method="post" action="/login">
    <h1>Outreach Cockpit</h1>
    <p class="sub">Enter the access password to continue.</p>
    <label for="pw">Password</label>
    <input id="pw" name="password" type="password" autofocus autocomplete="current-password">
    <button type="submit">Sign in</button>
    {{err}}
  </form>
</body></html>"""


@app.before_request
def _require_login():
    if not config.AUTH_ENABLED or session.get("authed"):
        return None
    if request.path == "/login":
        return None
    if request.path.startswith("/api/"):
        return jsonify({"error": "unauthorized"}), 401
    return redirect("/login")


@app.get("/login")
def login_page():
    if session.get("authed") or not config.AUTH_ENABLED:
        return redirect("/")
    return Response(_LOGIN_PAGE.replace("{{err}}", ""), mimetype="text/html")


@app.post("/login")
def login_submit():
    pw = request.form.get("password") or ""
    if config.APP_PASSWORD and hmac.compare_digest(pw, config.APP_PASSWORD):
        session["authed"] = True
        session.permanent = True
        return redirect("/")
    page = _LOGIN_PAGE.replace("{{err}}", '<p class="err">Incorrect password. Try again.</p>')
    return Response(page, mimetype="text/html", status=401)


@app.post("/logout")
def logout():
    session.clear()
    return redirect("/login")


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

    def distinct(col, table, extra=""):
        rows = conn.execute(f"SELECT DISTINCT {col} AS v FROM {table} {extra} ORDER BY v").fetchall()
        return [r["v"] for r in rows if r["v"]]

    def count(table):
        return conn.execute(f"SELECT COUNT(*) AS n FROM {table}").fetchone()["n"]

    out = {
        "stages": distinct("funding_stage", "funding"),
        "sectors": distinct("sector", "funding", "WHERE sector IS NOT NULL"),
        "tiers": distinct("priority_tier", "companies"),
        "statuses": distinct("status", "companies"),
        "counts": {
            "funding": count("funding"),
            "companies": count("companies"),
            "contacts": count("contacts"),
            "outreach": count("outreach"),
            "apm": conn.execute("SELECT COUNT(*) AS n FROM companies WHERE source = 'apm'").fetchone()["n"],
            "founders": conn.execute("SELECT COUNT(*) AS n FROM companies WHERE source = 'founders_office'").fetchone()["n"],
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
    if q.get("source"):
        where.append("source = ?"); params.append(q["source"])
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
    new_id = db.insert(
        conn,
        """INSERT INTO companies (name, category, why_qualifies, domain, priority_tier, status, notes, source)
           VALUES (?,?,?,?,?,?,?,?)""",
        (d.get("name"), d.get("category"), d.get("why_qualifies"), d.get("domain"),
         d.get("priority_tier"), d.get("status") or "Not Applied", d.get("notes"),
         d.get("source") or "manual"),
    )
    conn.close()
    return jsonify({"id": new_id})


@app.patch("/api/companies/<int:cid>")
def patch_company(cid):
    conn = db.get_conn()
    n = update_row(conn, "companies", cid, body(),
                   {"status", "notes", "date_applied", "priority_tier", "contact_referral", "category"})
    conn.close()
    return jsonify({"updated": n})


@app.delete("/api/companies/<int:cid>")
def delete_company(cid):
    conn = db.get_conn()
    conn.execute("DELETE FROM companies WHERE id = ?", (cid,))
    conn.commit()
    conn.close()
    return jsonify({"deleted": True})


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
    new_id = db.insert(
        conn,
        """INSERT INTO outreach
           (contact_id, company_name, person_name, channel, length, subject, body, framework,
            status, follow_up_at, notes, model)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (d.get("contact_id"), d.get("company_name"), d.get("person_name"), d.get("channel"),
         d.get("length"), d.get("subject"), d.get("body"), d.get("framework"),
         d.get("status") or "draft", d.get("follow_up_at"), d.get("notes"), d.get("model")),
    )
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
