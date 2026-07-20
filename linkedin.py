"""Fetch a LinkedIn profile via an Apify actor (default: HarvestAPI) and
normalize it into a shape the generator can use. Tolerant to varying actor
output keys; falls back to a mock profile in MOCK_MODE or without a token.
"""
import os

import requests

import config

APIFY_TIMEOUT = 180  # HarvestAPI Full mode can take a while


class LinkedInError(Exception):
    pass


# --- output normalization (tolerant to differing actor field names) ---------

def _first(d, *keys):
    for k in keys:
        v = d.get(k) if isinstance(d, dict) else None
        if v:
            return v
    return None


def _exp_str(e):
    if isinstance(e, str):
        return e
    if not isinstance(e, dict):
        return None
    title = _first(e, "title", "position", "role")
    company = _first(e, "companyName", "company", "organisation", "organization", "subtitle")
    span = _first(e, "dateRange", "duration", "date", "caption")
    bits = [b for b in [title, ("at " + company) if company else None, f"({span})" if span else None] if b]
    return " ".join(bits) or None


def _edu_str(e):
    if isinstance(e, str):
        return e
    if not isinstance(e, dict):
        return None
    school = _first(e, "schoolName", "school", "title", "institution")
    degree = _first(e, "degree", "degreeName", "fieldOfStudy", "subtitle")
    bits = [b for b in [school, ("— " + degree) if degree else None] if b]
    return " ".join(bits) or None


def normalize(item: dict) -> dict:
    """Map one Apify dataset item to our internal profile shape."""
    name = (_first(item, "name", "fullName", "full_name")
            or " ".join(filter(None, [_first(item, "firstName", "first_name"),
                                       _first(item, "lastName", "last_name")])) or None)
    headline = _first(item, "headline", "occupation", "subTitle", "sub_title", "title")
    about = _first(item, "about", "summary", "bio", "description")

    # HarvestAPI returns location as an object {linkedinText, countryCode, parsed}
    loc = _first(item, "location", "locationName", "geoLocationName", "addressWithCountry", "addressCountryOnly")
    if isinstance(loc, dict):
        loc = _first(loc, "linkedinText", "text", "name") or _first(loc.get("parsed") or {}, "city", "country")
    location = loc

    exp_raw = _first(item, "experience", "experiences", "positions", "workExperience") or []
    experiences = [s for s in (_exp_str(e) for e in exp_raw) if s][:5]

    edu_raw = _first(item, "education", "educations", "schools") or []
    education = [s for s in (_edu_str(e) for e in edu_raw) if s][:3]

    skills_raw = _first(item, "skills", "topSkills", "skillsList") or []
    skills = [s if isinstance(s, str) else _first(s, "name", "title") for s in skills_raw]
    skills = [s for s in skills if s][:12]

    posts_raw = _first(item, "posts", "recentPosts", "activity", "updates") or []
    posts = []
    for p in posts_raw[:3]:
        t = p if isinstance(p, str) else _first(p, "text", "content", "commentary", "title")
        if t:
            posts.append(str(t)[:400])

    # Prefer the summarized currentPosition, then the first experience, then headline.
    current_role, current_company = None, None
    cur = _first(item, "currentPosition")
    if isinstance(cur, list) and cur:
        cur = cur[0]
    if isinstance(cur, dict):
        current_role = _first(cur, "position", "title", "role")
        current_company = _first(cur, "companyName", "company")
    if not current_role and exp_raw and isinstance(exp_raw[0], dict):
        current_role = _first(exp_raw[0], "position", "title", "role")
        current_company = current_company or _first(exp_raw[0], "companyName", "company", "organization")
    current_role = current_role or headline

    return {
        "name": name,
        "headline": headline,
        "about": about,
        "location": location,
        "current_role": current_role,
        "current_company": current_company,
        "experiences": experiences,
        "education": education,
        "skills": skills,
        "recent_posts": posts,
    }


# --- Apify call -------------------------------------------------------------

def _build_input(url: str) -> dict:
    """Input body for the actor run. HarvestAPI's LinkedIn Profile Scraper
    takes profile URLs under `queries` with a `profileScraperMode`. These are
    overridable via env so a different actor can be pointed at without code
    changes."""
    key = os.getenv("APIFY_LINKEDIN_INPUT_KEY", "queries").strip()
    # HarvestAPI enum: "Profile details no email ($4 per 1k)" (default, cheaper)
    #                  or "Profile details + email search ($10 per 1k)".
    mode = os.getenv("APIFY_LINKEDIN_MODE", "Profile details no email ($4 per 1k)").strip()
    body = {key: [url]}
    if mode:
        body["profileScraperMode"] = mode
    return body


def _mock_profile(url: str) -> dict:
    return {
        "name": "Sample Founder",
        "headline": "Co-founder & CEO — building the future of X",
        "about": "0->1 product builder. Previously PM at a unicorn. Loves talking to users.",
        "location": "Bengaluru, India",
        "current_role": "Co-founder & CEO",
        "current_company": "Sample Co",
        "experiences": ["Co-founder & CEO at Sample Co (2024–present)",
                        "Senior PM at BigCo (2020–2024)"],
        "education": ["IIT Bombay — B.Tech"],
        "skills": ["Product Management", "Growth", "0-1"],
        "recent_posts": ["We just crossed 100k users — here's what we learned about activation..."],
        "_source_url": url,
    }


def fetch_profile(url: str):
    """Return (normalized_profile, is_mock). Raises LinkedInError on failure."""
    url = (url or "").strip()
    if not url:
        raise LinkedInError("No LinkedIn URL provided.")

    if config.MOCK_MODE or not config.has_apify():
        prof = _mock_profile(url)
        prof["_mock"] = True
        return prof, True

    actor = config.APIFY_LINKEDIN_ACTOR.replace("/", "~")
    endpoint = f"https://api.apify.com/v2/acts/{actor}/run-sync-get-dataset-items"
    try:
        r = requests.post(endpoint, params={"token": config.APIFY_TOKEN},
                          json=_build_input(url), timeout=APIFY_TIMEOUT)
    except requests.Timeout:
        raise LinkedInError("Apify timed out — the scraper took too long. Try again.")
    except requests.RequestException as e:
        raise LinkedInError(f"Could not reach Apify: {e}")

    if r.status_code == 402:
        raise LinkedInError("Apify credits exhausted (402). Top up your Apify account or use mock mode.")
    if r.status_code == 401:
        raise LinkedInError("Apify rejected the token (401). Check APIFY_TOKEN in .env.")
    if r.status_code >= 400:
        raise LinkedInError(f"Apify actor error {r.status_code}: {r.text[:300]}")

    try:
        items = r.json()
    except ValueError:
        raise LinkedInError("Apify returned a non-JSON response.")
    if not isinstance(items, list) or not items:
        raise LinkedInError("No profile data returned — the profile may be private, or the URL/actor is wrong.")

    prof = normalize(items[0])
    prof["_mock"] = False
    return prof, False
