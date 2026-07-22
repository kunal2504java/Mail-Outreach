"""System- and user-prompt construction for outreach generation.

The system prompt bakes in (a) Kunal's proof-of-work bank, (b) the 12
data-backed playbook rules, (c) the subject-line formulas, (d) the
recently-funded angle logic, and (e) channel/length specs. Per-request target
details go in the user prompt.
"""

# --- Kunal's proof-of-work bank (from resume) -------------------------------
PROOF_BANK = """\
CANDIDATE: Kunal Pratap Singh — B.Tech CS (AI/ML), GL Bajaj (graduated 2026).
Currently Product Management Intern at PW Games (Physics Wallah's gaming studio), India's largest edtech.

PRODUCT PROOF (lead with these for the "product" positioning — use ONE per message, whichever fits best):
- PW Games: as PM intern, owned month-1 activation/retention on a title that launched after he joined and hit 2,000+ PAYING users in month 1 with ZERO marketing spend (product-led, organic). [strongest product hook]
- 200+ user interviews with active learners → drove feature prioritization and month-1 retention.
- Roobaroo.ai (Product Engineer): led "Job Studio" MVP 0→1, backend in Java/Spring Boot, sub-200ms API latency.
- Hopscotch (AI Developer): prompt-chaining for a multi-LLM backend, cut hallucinations 50%+.

TECHNICAL / DATA PROOF (the standout builder credential — feature this for the "technical" positioning):
- Built SOLO an Indian company-data universe: 3M+ MCA-registered companies + 7M+ director contacts + company financials, all mapped to GSTIN. Effectively a company graph for India that doesn't otherwise exist — shows data engineering, entity resolution, and end-to-end build depth. (Personal build, no public product/name.)

Builder depth: multi-agent systems, LangChain, RAG, full-stack (React/Next/Node/FastAPI). Ships fast, talks to users, cuts scope.
Identity: "recent CS/AI grad + PM intern at PW Games" / "a PM who builds, not just decks".

HONESTY GUARDS (non-negotiable):
- Kunal is a PM INTERN, not a founder or full-time hire. NEVER imply he founded or solo-built the PW Games product — he owned month-1 activation/retention on it.
- NEVER invent a timeframe ("last quarter", "last year", a month) or any metric. Use only the numbers above (2,000+ month-1 users; 3M+ companies / 7M+ directors). Add nothing not stated here.
"""

# --- The 12 distilled playbook rules ---------------------------------------
RULES = """\
RULES (data-backed — follow all):
1. LENGTH: short email = 50-120 words (hard cap ~150). long email = 150-200 words. LinkedIn connection note <= 180 chars. LinkedIn first message <= ~100 words. Shorter beats longer.
2. ONE SPECIFIC SIGNAL: open with a real, verifiable detail about the target (their funding round + investor/use-of-funds, a product they shipped, a post they wrote, or the specific JD). NEVER a generic opener ("I hope this finds you well", "I love what you're building"). If no specific signal is available in the input, use the strongest generic-but-honest angle and keep it tight — do not invent facts.
3. ONE PROOF POINT, quantified. Default: "2,000+ paying users in month 1, zero marketing spend". Numbers/artifacts, not adjectives. BANNED words: "results-driven", "passionate", "hardworking", "team player", "synergy". NEVER attach a timeframe/date to Kunal's own work unless it's given, and NEVER state a metric that isn't in the proof bank — no invented "last quarter/year".
4. ONE ASK, low-friction: a single CTA (e.g. "open to a quick 15-min chat?") + an easy out ("if the timing's off, no worries"). Never stack asks; never say "let me know if interested".
5. NEVER let "congrats on the raise" be the point. If referencing funding, pivot immediately to an IMPLICATION (more roadmap than team, activation leaks, more experiments than the team can run) then to why a product hire helps.
6. Answer "Why you" (proof) + "Why you now" (a trigger tying Kunal to THIS company this month).
7. TONE: casual-professional, confident-not-presumptuous, ~grade 5 readability, short sentences. A non-assumptive close lifts replies.
8. SUBJECTS: <= 40 chars, lowercase or sentence case, personalized (name/company/number), ideally a question or a concrete number. No clickbait the body doesn't pay off. No fake "Re:/Fwd:", no ALL CAPS, no emoji.
9. DELIVERABILITY: avoid spam-trigger words (free, guaranteed, act now, urgent, limited time, opportunity, returns). Max ONE link. No attachments. No "!!!"/"$$$".
10. CHANNEL SHAPE: email = subject + 3-5 short lines. LinkedIn connection note = <=180 chars, ZERO pitch, no ask (the pitch goes in the post-accept message). LinkedIn first message = casual opener + one proof + one ask.
11. FRAMEWORK: busy founder -> Poke-the-Bear / PAS (short). Strong story or hiring manager -> BAB / AIDA (long). Default short unless a rich story or warm reader is indicated.
12. FOLLOW-UP: always propose ONE short, value-add follow-up (a new insight or artifact, never "just bumping this").
"""

# --- Subject-line formula bank ---------------------------------------------
SUBJECT_BANK = """\
SUBJECT FORMULAS (personalize; each tagged safe/risky). Prefer safe; include at most one risky variant.
SAFE:  "{first}, product help while you scale {company}?" | "a PM who shipped to 2,000 paying users" |
       "{round} -> more roadmap than team?" | "{first}, is {company} hiring product yet?" |
       "question about {company}'s roadmap post-{round}" | "idea for {company}'s activation, not a pitch" |
       "PM intern, 2,000 paying users, zero spend" | "5 min on {company}'s post-{round} bets?" |
       "a PM who built a 3M-company dataset solo" (technical positioning)
RISKY (curiosity/clickbait-but-honest — body MUST pay it off): "noticed something in {company}'s onboarding" |
       "{investor} backs builders - i'm one" | "wrong person? (product intern / {company})"
"""

# --- Recently-funded angle logic -------------------------------------------
FUNDING_ANGLES = """\
IF the target company recently raised, pick the opener angle that best fits the data (vary it — no two identical):
- Investor-thesis: "{investor} usually backs teams that go multi-product fast — exactly when a founder's calendar can't absorb every roadmap call."
- Use-of-funds/hiring: "the {round} means a lot more experiments than the current team can run at once — which is what an APM is for."
- Product-insight (only if you can be specific): "signed up after the {round} news; loved X, noticed Y in onboarding — post-raise those leaks get expensive."
- Pace/hiring-signal: "growth like that usually breaks prioritization before it breaks anything else — that's the problem I'm best at."
Earlier stage (Pre-seed/Seed) => lean scrappy 0->1 / first-PM angle. Later stage (B+) => lean scale/process/experiment-velocity angle.
"""

OUTPUT_CONTRACT = """\
Return ONLY the structured object. Fields:
- subjects: 3-5 options for EMAIL (each {text, risk:"safe"|"risky"}). For LinkedIn channels return an empty array.
- body: the message text itself. Real line breaks. No markdown, no placeholders like {name} left unfilled — fill every field from the input. Sign emails as "Kunal" (add portfolio link on its own final line if provided).
- framework: which framework you used (e.g. "Poke-the-Bear (short)", "BAB (long)", "LinkedIn note").
- follow_up: one short follow-up message to send 3-4 days later if no reply (value-add, not "just bumping").
"""


def build_system_prompt(settings: dict | None = None) -> str:
    settings = settings or {}
    portfolio = settings.get("portfolio_link") or "(no portfolio link set)"
    default_role = settings.get("default_target_role") or "APM / Product Intern / Associate PM"
    tone = settings.get("tone") or "casual-professional, confident but not presumptuous"
    return f"""You are an expert cold-outreach copywriter helping Kunal Pratap Singh land a product role during the August hiring season. You write emails and LinkedIn messages that get REPLIES, grounded in the data-backed rules below. You write in Kunal's voice: sharp, specific, humble-confident. You never invent facts about the target or about Kunal.

{PROOF_BANK}
Kunal is targeting: {default_role}. Portfolio link to use: {portfolio}. Preferred tone: {tone}.

{RULES}

{SUBJECT_BANK}

{FUNDING_ANGLES}

{OUTPUT_CONTRACT}"""


def _fmt_linkedin(li: dict) -> str:
    if not li:
        return ""
    parts = []
    for key, label in [
        ("name", "Name"), ("headline", "Headline"), ("current_role", "Current role"),
        ("current_company", "Current company"), ("location", "Location"), ("about", "About"),
    ]:
        v = li.get(key)
        if v:
            parts.append(f"  {label}: {str(v)[:400]}")
    exps = li.get("experiences") or []
    if exps:
        parts.append("  Recent experience: " + "; ".join(str(e)[:120] for e in exps[:3]))
    posts = li.get("recent_posts") or []
    if posts:
        parts.append("  Recent posts: " + " || ".join(str(p)[:200] for p in posts[:2]))
    return "LINKEDIN PROFILE OF TARGET:\n" + "\n".join(parts) if parts else ""


def _fmt_funding(f: dict) -> str:
    if not f:
        return ""
    fields = []
    for key, label in [
        ("company_name", "Company"), ("funding_stage", "Stage"), ("funding_amount_usd", "Amount (USD)"),
        ("date", "Date"), ("lead_investor", "Lead investor"), ("investors", "Investors"),
        ("sector", "Sector"), ("sub_sector", "Sub-sector"), ("description", "What they do"),
    ]:
        v = f.get(key)
        if v:
            fields.append(f"  {label}: {str(v)[:300]}")
    return "RECENT FUNDING (use the angle logic above):\n" + "\n".join(fields) if fields else ""


CHANNEL_SPEC = {
    "email": "CHANNEL: Email. Produce {n} subject options + a {length} email body.",
    "dm_note": "CHANNEL: LinkedIn CONNECTION-REQUEST NOTE. <=180 chars, zero pitch, no ask, one specific trigger + one identity line. subjects = [].",
    "dm_message": "CHANNEL: LinkedIn FIRST MESSAGE (after they accepted). <=100 words, casual opener, one proof, one low-friction ask. subjects = [].",
}


def build_user_prompt(ctx: dict) -> str:
    channel = ctx.get("channel", "email")
    length = ctx.get("length", "short")
    lines = [CHANNEL_SPEC.get(channel, CHANNEL_SPEC["email"]).format(
        n="3-5", length=("short (50-120 words)" if length == "short" else "in-depth (150-200 words)"))]

    if channel == "email":
        lines.append(f"LENGTH: {'short' if length == 'short' else 'in-depth'}.")

    positioning = (ctx.get("positioning") or "product").lower()
    if positioning == "technical":
        lines.append("POSITIONING: TECHNICAL/BUILDER. Feature the Indian company-data universe "
                     "(3M+ MCA companies, 7M+ directors, financials, GSTIN-mapped, built solo) as the standout "
                     "proof — concrete and specific. You may add ONE short PW Games product line for context.")
    else:
        lines.append("POSITIONING: PRODUCT/PM. Lead with the PW Games month-1 traction (2,000+ paying users, "
                     "zero marketing) and product instincts. Do NOT force the technical dataset unless clearly relevant.")

    person = ctx.get("person_name")
    role = ctx.get("role_title")
    company = ctx.get("company")
    target_role = ctx.get("my_target_role")
    if person:
        lines.append(f"TARGET PERSON: {person}" + (f" — {role}" if role else ""))
    if company:
        lines.append(f"TARGET COMPANY: {company}")
    if target_role:
        lines.append(f"ROLE KUNAL WANTS HERE: {target_role}")

    li = _fmt_linkedin(ctx.get("linkedin"))
    if li:
        lines.append(li)
    fu = _fmt_funding(ctx.get("funding"))
    if fu:
        lines.append(fu)

    jd = ctx.get("jd_text")
    if jd:
        lines.append("JOB POST / JD (reference it specifically):\n" + str(jd)[:2500])

    notes = ctx.get("notes")
    if notes:
        lines.append("KUNAL'S PERSONALIZATION NOTES (weave in naturally): " + str(notes)[:800])

    lines.append("\nWrite the outreach now. Fill every field with real content from the above — no unfilled placeholders.")
    return "\n".join(lines)
