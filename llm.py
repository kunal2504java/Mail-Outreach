"""Claude client: turns a target context into subject options + body.

Uses the Anthropic SDK with structured outputs so the UI always gets a
well-shaped object. Falls back to canned responses in MOCK_MODE.
"""
import json

import config
from prompts import build_system_prompt, build_user_prompt

# JSON schema the model must fill (structured outputs).
OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "subjects": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "risk": {"type": "string", "enum": ["safe", "risky"]},
                },
                "required": ["text", "risk"],
                "additionalProperties": False,
            },
        },
        "body": {"type": "string"},
        "framework": {"type": "string"},
        "follow_up": {"type": "string"},
    },
    "required": ["subjects", "body", "framework", "follow_up"],
    "additionalProperties": False,
}


class LLMError(Exception):
    pass


def _mock(ctx: dict) -> dict:
    """Canned, input-aware response so the UI is fully clickable with no credits."""
    company = ctx.get("company") or "the company"
    person = (ctx.get("person_name") or "there").split()[0]
    channel = ctx.get("channel", "email")
    length = ctx.get("length", "short")
    fund = ctx.get("funding") or {}
    stage = fund.get("funding_stage")
    angle = (ctx.get("angle") or ctx.get("positioning") or "apm").lower()
    # Natural phrasing whether or not a funding round is attached.
    since = f"since the {stage} round" if stage else "for a while"
    after = f"after the {stage} round" if stage else "right now"
    raise_open = (f"Saw {company} just raised its {stage} round — congrats. Right after a raise is usually when the roadmap outgrows the team."
                  if stage else
                  f"Been following {company} — you're clearly moving fast, and that's usually when the roadmap outgrows the team.")

    if angle.startswith("founder"):
        identity = "an operator + builder, currently in Founder's Office at Mindcase"
        proof = ("at Mindcase I drove product adoption across 10+ BCG teams and enterprise accounts like PhonePe, "
                 "ran outbound that opened new verticals, and built India's largest company dataset (CIN->GSTIN, 3M+ companies)")
        ask_role = "a founder's-office seat"
    elif angle == "product":
        identity = "a recent CS/AI grad + PM intern at PW Games"
        proof = "I owned month-1 activation on a title that hit 2,000+ paying users in its first month, zero marketing"
        ask_role = "a product role"
    else:  # apm
        identity = "an early-career product person (PM intern + Founder's Office at Mindcase) looking to grow into a full PM"
        proof = ("I've shipped product at Roobaroo (Job Studio 0->1) and at Mindcase turned hands-on usage into "
                 "product recommendations engineering shipped, plus built India's largest company dataset")
        ask_role = "the APM seat"

    if channel == "dm_note":
        return {
            "subjects": [],
            "body": (f"Hi {person} — following {company} {since}. I'm {identity} who builds for users, "
                     f"not decks. Would love to connect."),
            "framework": "LinkedIn note (mock)",
            "follow_up": "After they accept, send the first message with one proof point + a 15-min ask.",
        }
    if channel == "dm_message":
        return {
            "subjects": [],
            "body": (f"Thanks for connecting, {person}!\n\nWon't bury the lede: I'm after {ask_role}, and "
                     f"{company} is high on my list {after}.\n\nQuick proof I'm not all talk — {proof}.\n\n"
                     f"Are you (or someone on your team) open to a 15-min chat?"),
            "framework": "LinkedIn first message (mock)",
            "follow_up": "3-4 days later: share one concrete product idea for their onboarding as a value-add.",
        }

    if length == "long":
        body = (f"Hi {person},\n\nI've been following {company} {since} — the pace you're moving at is "
                f"exactly the phase where roadmaps outgrow the team.\n\nQuick why I'm writing: {proof}. "
                f"(I'm {identity}.)\n\nSame instincts — talk to users, cut scope, ship fast — would help "
                f"{company} turn that momentum into shipped experiments.\n\nOpen to a 15-min chat about "
                f"{ask_role}? If the timing's off, no worries at all.\n\nThanks for reading,\nKunal")
    else:
        body = (f"Hi {person},\n\n{raise_open}\n\nI'm {identity}. Most relevant: {proof}.\n\nWorth a 15-min "
                f"chat about {ask_role} at {company}?\n\nKunal")

    return {
        "subjects": [
            {"text": f"{person}, product help while you scale {company}?", "risk": "safe"},
            ({"text": "operator / founder's-office hire, ready to ship", "risk": "safe"} if angle.startswith("founder")
             else {"text": "APM who ships (not just decks)", "risk": "safe"} if angle == "apm"
             else {"text": "a PM who shipped to 2,000 paying users", "risk": "safe"}),
            {"text": f"{person}, is {company} hiring product yet?", "risk": "safe"},
            {"text": f"noticed something in {company}'s onboarding", "risk": "risky"},
        ],
        "body": body,
        "framework": ("BAB (long, mock)" if length == "long" else "Poke-the-Bear (short, mock)"),
        "follow_up": f"3-4 days later: 'One idea for {company}'s activation —' then a specific, concrete suggestion.",
    }


def generate(ctx: dict, settings: dict | None = None) -> dict:
    """Generate outreach for a target context. Returns the structured dict."""
    if config.MOCK_MODE or not config.has_anthropic():
        result = _mock(ctx)
        result["_mock"] = True
        result["_model"] = "mock"
        return result

    import anthropic

    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    system = build_system_prompt(settings)
    user = build_user_prompt(ctx)

    try:
        resp = client.messages.create(
            model=config.CLAUDE_MODEL,
            max_tokens=4000,
            thinking={"type": "disabled"},
            system=system,
            messages=[{"role": "user", "content": user}],
            output_config={"format": {"type": "json_schema", "schema": OUTPUT_SCHEMA}},
        )
    except anthropic.APIStatusError as e:
        raise LLMError(f"Claude API error ({e.status_code}): {getattr(e, 'message', str(e))}")
    except anthropic.APIConnectionError:
        raise LLMError("Could not reach the Claude API — check your internet connection.")
    except Exception as e:  # noqa: BLE001 — surface anything else cleanly to the UI
        raise LLMError(f"Claude call failed: {e}")

    text = next((b.text for b in resp.content if getattr(b, "type", None) == "text"), None)
    if not text:
        raise LLMError("Claude returned no text output.")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        raise LLMError("Claude returned malformed JSON.")

    data["_mock"] = False
    data["_model"] = resp.model
    return data
