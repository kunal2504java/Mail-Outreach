# Outreach Cockpit

A local web app that turns *a person / company / job post* into a polished,
personalized **cold email or LinkedIn DM** — with honest-but-clickbaity subject
lines — and tracks every message from **draft → sent → replied**. Your résumé's
proof-of-work is baked into the AI, so drafts sound like you.

Built for the August hiring season, targeting founders / hiring managers / heads
of product at (mostly Indian) **recently-funded** startups.

---

## Quick start (Windows)

1. **Double-click `start.bat`.**
   - First run creates a `.env` file and stops. Open `.env`, paste your keys
     (see below), and run `start.bat` again.
   - It installs dependencies, seeds the database from your spreadsheets, and
     opens `http://127.0.0.1:5000` in your browser.
2. That's it. Close the terminal window to stop the app.

> You can try the whole app immediately with **`MOCK_MODE=1`** (the default) —
> it uses canned AI/LinkedIn responses and spends **zero API credits**. Set
> `MOCK_MODE=0` in `.env` when you're ready for real drafts.

### Manual start (any OS)

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows   (source .venv/bin/activate on mac/linux)
pip install -r requirements.txt
python seed.py                # loads the spreadsheets into tracker.db
python app.py                 # → http://127.0.0.1:5000
```

---

## Getting your keys

Put these in `.env` (copied from `.env.example`):

| Key | Where to get it | Needed for |
|---|---|---|
| `ANTHROPIC_API_KEY` | https://console.anthropic.com/settings/keys | Drafting emails/DMs |
| `APIFY_TOKEN` | https://console.apify.com/account/integrations | Fetching LinkedIn profiles |

Keys live only in `.env` on your machine — they are **never** sent to the browser.

- **Model:** `CLAUDE_MODEL=claude-sonnet-5` (fast, excellent copy). Switch to
  `claude-opus-4-8` for maximum quality.
- **LinkedIn actor:** defaults to HarvestAPI's `harvestapi/linkedin-profile-scraper`
  (~$4 per 1,000 profiles). Change `APIFY_LINKEDIN_ACTOR` to use a different one.

---

## The workflow

1. **Funding** — browse the last ~4 months of funded startups (search / filter by
   stage, sector, min amount). Hit **Draft** on any deal to jump into Compose with
   the round attached, or **+ Pipeline** to add it to your target list.
2. **Contacts** — search your 2,446 imported people. **Draft** pulls their name,
   role, and LinkedIn URL into Compose.
3. **Compose** (the core):
   - Pick an input: a **LinkedIn URL** (→ *Fetch* pulls the profile via Apify),
     a **company + role**, or a **pasted JD / LinkedIn post**.
   - Add personalization notes ("saw they posted about X").
   - Choose **channel** (Email / LinkedIn connection note / LinkedIn message) and
     **length** (Short / In-depth).
   - **Generate** → get 3–5 subject options (tagged *safe* / *risky*) + an editable
     email in a preview frame + a follow-up suggestion. Copy any piece, **Save to
     tracker**, or **Open in Gmail** — pops open a prefilled Gmail compose window
     (pick Acct 1/2/3 for your three inboxes) so every send stays 100% human. No
     OAuth setup; Gmail auto-saves it as a draft. This is the deliverability-smart
     alternative to full auto-send.
4. **Pipeline** — your 362 target companies with tier / status / notes (edit inline).
5. **Tracker** — every draft with its status (draft → sent → replied → no-reply)
   and follow-up date.

The AI follows a data-backed playbook (see `docs/research/cold-outreach-playbook.md`):
one specific signal, one quantified proof point, one low-friction ask, ≤40-char
subject lines, and a different opener angle per funding stage.

---

## Adding more data later

The database seeds from two spreadsheets in this folder:
`india_vc_funding_2026-07-08_full.xlsx` and `APM-Product-Intern-Tracker.xlsx`.

```bash
python seed.py                       # recent funding (~120 days) + full tracker
python seed.py --days 90             # tighter recency window for funding
python seed.py --all                 # ALL funding history, not just recent
python seed.py --funding newsheet.xlsx   # seed funding from a new sheet
```

Re-seeding reloads funding / companies / contacts but **never** touches your saved
outreach drafts.

---

## Project layout

```
app.py         Flask server (serves UI, proxies Claude + Apify, DB API)
config.py      loads .env
db.py          SQLite schema + helpers
seed.py        spreadsheets → tracker.db
prompts.py     system prompt: résumé proof bank + 12 playbook rules + formulas
llm.py         Claude client (structured outputs) + mock mode
linkedin.py    Apify/HarvestAPI fetch + tolerant field mapper + mock mode
static/        the UI (index.html, css/, js/) — no build step
tests/         python tests/test_seed.py · python tests/test_api.py
docs/          research playbook + design spec
```

## Tests

```bash
python tests/test_seed.py    # data-layer checks
python tests/test_api.py     # API smoke tests (runs in mock mode, no credits)
```

## Costs (live mode)

Tiny per draft — a generation is ~1–2K input + ~500 output tokens (fractions of a
cent on Sonnet). LinkedIn fetches are ~$0.004 each via HarvestAPI. Mock mode is free.

## Troubleshooting

- **"not set" keys / features disabled** → add keys to `.env` and restart.
- **LinkedIn fetch fails** → the profile may be private, or Apify credits are out;
  the app falls back to letting you type notes manually.
- **Want to reset the pipeline** → delete `tracker.db` and run `python seed.py`.
