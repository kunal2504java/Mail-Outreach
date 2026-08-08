"""System- and user-prompt construction for outreach generation.

The system prompt bakes in (a) Kunal's proof-of-work bank, (b) the 12
data-backed playbook rules, (c) the subject-line formulas, (d) the
recently-funded angle logic, and (e) channel/length specs. Per-request target
details go in the user prompt.
"""

# --- Kunal's proof-of-work bank (from resume) -------------------------------
PROOF_BANK = """\
CANDIDATE: Kunal Pratap Singh — B.Tech CS (AI/ML), GL Bajaj (graduated 2026). Early-career product + operator. He has TWO resumes; match the email to the ANGLE chosen in the user prompt and do NOT blend both profiles in one email.

PROFILE A — PRODUCT / PM (PM-intern resume):
- PW Games (PM Intern): owned month-1 activation/retention on a title that hit 2,000+ PAYING users in month 1 with ZERO marketing spend (product-led, organic). [strongest product hook]
- 200+ user interviews with active learners → drove prioritization and month-1 retention.

PROFILE B — FOUNDER'S OFFICE / APM (Founder's Office resume, current full-time role):
- Mindcase (Founder's Office): drove product adoption across 10+ BCG teams plus enterprise accounts incl. PhonePe & Prestige — owned onboarding, feedback loops, account expansion; ran outbound campaigns that opened new industry verticals from cold pipeline; turned hands-on usage + client conversations into product recommendations shipped by engineering.
- Mindcase build: built the largest company dataset in the Indian market — CIN→GSTIN entity mapping with linked director details + company financials (3M+ companies, 7M+ directors), powering entity-resolution / diligence workflows on the platform.
- Roobaroo.ai (Product Engineer): led "Job Studio" MVP 0→1; backend in Java/Spring Boot, sub-200ms API latency.
- Hopscotch Games (AI Developer): prompt-chaining for a multi-LLM backend, cut hallucinations 50%+.

SHARED: builder depth — multi-agent systems, LangChain, RAG, full-stack (React/Next/Node/FastAPI). Ships fast, talks to users, cuts scope.

HONESTY GUARDS (non-negotiable):
- Kunal is EARLY-CAREER: a PM INTERN (Profile A) and a Founder's-Office operator (Profile B) — NOT a founder, senior PM, or full Product Manager. Never inflate the title. For APM outreach he may say he wants to GROW INTO a PM role; never claim he already is one.
- The Indian company dataset was built AT MINDCASE (his founder's-office role) — never call it a personal side-project or claim he owns it as his own product.
- Match the email to the chosen ANGLE's profile; never blend PW Games and Mindcase facts into a single email.
- NEVER invent a timeframe ("last quarter/year", a month) or any metric not listed above.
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
       "operator / founder's-office hire for {company}?" | "APM who ships (not just decks)" |
       "5 min on {company}'s post-{round} bets?" | "built india's largest company dataset (CIN->GSTIN)"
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

    angle = (ctx.get("angle") or ctx.get("positioning") or "apm").lower()
    if angle.startswith("founder"):
        lines.append("ANGLE: FOUNDER'S OFFICE. Pitch Kunal as a founder's right-hand / generalist operator using "
                     "PROFILE B (Founder's Office resume): adoption across 10+ BCG teams + PhonePe/Prestige, outbound "
                     "that opened new verticals, product recos shipped by eng, and the India company-data build. "
                     "ASK for a founder's-office / early-operator seat. Emphasize 0-to-1, ownership, range.")
    elif angle == "apm":
        lines.append("ANGLE: APM (early-career product). Pitch Kunal for an APM / associate-PM seat using PROFILE B "
                     "(Founder's Office resume, full-time) as credibility: product ownership at Roobaroo, product recos "
                     "shipped at Mindcase, and the company-data build. Signal PM-track ambition HONESTLY (wants to grow "
                     "into a full PM) — never claim he already is a PM. ASK for the APM seat.")
    else:  # product / pm
        lines.append("ANGLE: PRODUCT/PM. Lead from PROFILE A (PM-intern resume): PW Games month-1 traction "
                     "(2,000+ paying users, zero marketing) and product instincts. ASK for a product role. "
                     "Do NOT blend in the Mindcase facts.")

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
