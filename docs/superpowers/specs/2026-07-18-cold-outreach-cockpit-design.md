# Cold Outreach Cockpit — Design Spec

**Date:** 2026-07-18
**Owner:** Kunal Pratap Singh (PM Intern @ Physics Wallah)
**Status:** Approved — proceeding to build

## 1. Purpose

A local web app that turns *"here's a person / company / job post"* into a polished, personalized **email** (short or in-depth) and/or **LinkedIn DM**, with **honest-but-clickbaity subject lines**, and tracks every message from draft → sent → replied. The user's resume proof-of-work is baked into the AI so drafts sound like him. Built for the August hiring season, targeting founders / hiring managers / heads of product at (mostly Indian) recently-funded startups.

## 2. Goals & non-goals

**Goals**
- One-screen "Compose" flow: input a LinkedIn URL, a company+role, or a pasted JD → get subject options + body for email and/or LinkedIn DM, short or in-depth.
- Personalize using fetched LinkedIn profile data (Apify/HarvestAPI) and/or recently-funded-company data.
- A browsable "recently funded" view (last ~4 months, re-seedable) with per-company outreach.
- Reuse the user's existing pipeline: import 363 companies + 2,446 contacts from `APM-Product-Intern-Tracker.xlsx`.
- Track outreach status (draft → sent → replied → no-reply) with follow-up dates.
- Copy AI/copywriting rules from the researched playbook (`docs/research/cold-outreach-playbook.md`).

**Non-goals (v1)**
- No automated sending / mass mailing (draft-and-copy only; "push to Gmail draft" is a possible later add-on).
- No email warm-up, tracking pixels, or deliverability automation.
- No auth / multi-user (single local user).
- No React/build pipeline.

## 3. Architecture

Local **Flask** app; backend proxies both APIs so keys never reach the browser. Vanilla-JS SPA served as static files. **SQLite** for all data.

```
Email/
  app.py                 Flask app: routes + static serving
  config.py              loads .env, exposes settings, mock-mode flag
  db.py                  SQLite connection + schema + query helpers
  seed.py                parse xlsx -> DB (funding, companies, contacts); re-runnable
  llm.py                 Claude API client + system-prompt builder + structured output
  linkedin.py            Apify/HarvestAPI actor call + tolerant field mapper
  prompts.py             system-prompt text: resume proof bank + playbook rules + formulas
  requirements.txt
  .env.example           ANTHROPIC_API_KEY, APIFY_TOKEN, APIFY_LINKEDIN_ACTOR, CLAUDE_MODEL, MOCK_MODE
  start.bat              create venv, install, seed if empty, run, open browser
  README.md
  tracker.db             SQLite (generated)
  data/
    india_vc_funding_2026-07-08_full.xlsx     (source, copied/kept)
    APM-Product-Intern-Tracker.xlsx           (source)
  static/
    index.html
    css/styles.css
    js/app.js            router + views + API calls
  tests/
    test_seed.py         row counts + encoding cleanup
    test_api.py          route smoke tests (mock mode)
```

## 4. Data model (SQLite)

- **funding** — recently-funded deals. Columns (subset of the 26): `id, company_name, funding_amount_usd, funding_stage, investors, lead_investor, sector, sub_sector, city, date, founders, description, founded_year, website, company_total_funding_usd, funding_round_count, linkedin, twitter, in_pipeline(bool), created_at`. Seeded with deals from the last ~4 months (date >= 2026-03-18 relative to file); a `--all` seed flag can load everything.
- **companies** — target pipeline (from tracker). `id, name, category, why_qualifies, domain, priority_tier, status, date_applied, contact_referral, notes, source(tracker|funding|manual), created_at`.
- **contacts** — people. `id, company_name, person_name, role_title, linkedin_url, snippet, source, found_date, cached_profile_json(text), cached_at, created_at`.
- **outreach** — every draft/sent message. `id, contact_id(fk null), company_name, channel(email|dm_note|dm_message), length(short|long), subject, body, framework, status(draft|sent|replied|no_reply|bounced), sent_at, follow_up_at, notes, model, created_at`.
- **settings** — non-secret key/value (default sender name, portfolio link, default target role, tone, model override).

Encoding cleanup on seed: the Excel has mojibake (`&` → `&amp;`, `�`, smart quotes). `seed.py` normalizes text (html-unescape, fix common mojibake, strip).

## 5. Integrations

### 5.1 Claude (`llm.py`, `prompts.py`)
- `anthropic` Python SDK. Default model `claude-sonnet-5` (configurable to `claude-opus-4-8`).
- **System prompt** assembled from: (a) Kunal's proof-of-work bank (PW Games → 2,000+ paying users zero-spend, 200+ interviews, Job Studio MVP sub-200ms, multi-agent/AI depth, ResumeOnSteroids etc.), (b) the 12 distilled playbook rules, (c) subject-line formulas (safe/risky), (d) funding-angle logic, (e) channel/length specs.
- **User prompt** = the specific target context (profile JSON / company+role / JD text) + user personalization notes + chosen channel + length + target role.
- **Structured output**: force a tool/JSON schema returning `{subjects:[{text,risk}], body, framework, follow_up, notes}`. Retry once on parse failure.
- Adapts opener to funding stage/recency/sector/investor so "every funded company gets a slightly different pattern."

### 5.2 Apify / LinkedIn (`linkedin.py`)
- Default actor `harvestapi/linkedin-profile-scraper` (configurable via `APIFY_LINKEDIN_ACTOR`).
- Call `POST https://api.apify.com/v2/acts/{actor}/run-sync-get-dataset-items?token=...` with the actor's input JSON for one profile URL; response is an array of dataset items.
- **Tolerant field mapper** normalizes output → `{name, headline, about, location, current_role, current_company, experiences:[...], education:[...], skills:[...], recent_posts:[...], raw}` regardless of exact key names (checks multiple candidate keys). (Exact HarvestAPI schema confirmed during build.)
- Cache result into `contacts.cached_profile_json` so re-drafting is free.
- Graceful failure: private/blocked/timeout → return a clear error; UI falls back to manual notes.

### 5.3 Mock mode
`MOCK_MODE=1` (or per-request) returns canned Claude + Apify responses so the whole UI is clickable without spending credits. Used in tests and for demoing.

## 6. Frontend (6 views)

1. **Compose** (default): input-mode tabs — (a) LinkedIn URL → Fetch → editable highlights; (b) Company + role picker (from pipeline/funding or free text); (c) paste JD/post. Personalization notes box. Channel (Email / DM / both) + Length (Short / In-depth / both) toggles. Generate → subject options (with safe/risky tag) + body, each with Copy / Regenerate / Edit / Save-to-tracker. Optional follow-up suggestion.
2. **Funding**: table of recent deals; search + filters (stage, sector, city, min amount, date). Row actions: Draft outreach · Add to pipeline · open LinkedIn/site.
3. **Pipeline**: 363 companies by tier/status; inline edit status & notes; view linked contacts; Draft.
4. **Contacts**: 2,446 people, searchable by company/role; Fetch LinkedIn; Draft.
5. **Tracker**: all outreach with status + follow-up dates; filter by status; update status inline.
6. **Settings**: model, Apify actor id, default sender/portfolio/role, tone, mock-mode toggle. Secrets shown as "set in `.env`."

Design: clean, modern, single accent color, good spacing, readable tables, keyboard-friendly. Uses the frontend-design skill during build. No external CDNs (offline-safe; any lib vendored locally).

## 7. Error handling
- Missing keys → setup banner with instructions; features that need keys are disabled with a tooltip.
- Apify errors (private profile, 402 credits, timeout) → inline message + manual-notes fallback.
- Claude errors → surface message; JSON parse failure → one retry then raw text.
- Seed idempotency: re-running upserts, doesn't duplicate.

## 8. Setup & run
- `start.bat`: create venv → `pip install -r requirements.txt` → if `tracker.db` missing, run `seed.py` → `python app.py` → open `http://127.0.0.1:5000`.
- `.env.example` copied to `.env` by the user, who fills in keys.
- `python seed.py --all` re-seeds full funding history; `python seed.py --funding path.xlsx` seeds a new sheet later.

## 9. Testing / verification
- `tests/test_seed.py`: correct row counts (241 recent funding, 363 companies, 2,446 contacts), encoding cleaned.
- `tests/test_api.py`: routes return expected shapes in MOCK_MODE.
- Manual: run app in mock mode, click through all 6 views, generate an email + a DM (verify skill at the end).

## 10. Build order
1. Scaffold: folders, `requirements.txt`, `.env.example`, `config.py`, `start.bat`, `README.md`.
2. `db.py` schema + helpers.
3. `seed.py`: parse both xlsx (encoding cleanup, recent-funding filter) → DB; unit test.
4. `prompts.py` + `llm.py`: system prompt from playbook + resume; structured output; mock.
5. `linkedin.py`: Apify Harvest call + mapper (using confirmed schema); mock.
6. `app.py`: routes (companies, contacts, funding, outreach CRUD, /generate, /linkedin/fetch, /settings) + static serving.
7. `static/`: UI for the 6 views (frontend-design).
8. Tests + end-to-end run in mock mode; then a real generate if keys present.
9. README with run instructions; hand off.

## 11. Future (out of scope now)
- Push to Gmail draft (Gmail connector is available).
- Follow-up scheduler / reminders.
- A/B tracking of subject lines against reply rate.
- Bulk generate for a filtered list.
