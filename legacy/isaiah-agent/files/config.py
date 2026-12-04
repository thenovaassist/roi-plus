"""
Configuration — All settings, constants, and playbook rules.
"""
import os
from dotenv import load_dotenv

load_dotenv()

# ── Credentials ──────────────────────────────────────────
FUB_API_KEY = os.getenv("FUB_API_KEY")
FUB_EMAIL = os.getenv("FUB_EMAIL")
FUB_PASSWORD = os.getenv("FUB_PASSWORD")
FUB_BASE_URL = os.getenv("FUB_BASE_URL", "https://brianburds.followupboss.com")
FUB_API_URL = "https://api.followupboss.com/v1"
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")

# ── ElevenLabs Conversational AI (Voice Calling) ─────────
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "")
ELEVENLABS_AGENT_ID = os.getenv("ELEVENLABS_AGENT_ID", "")
ELEVENLABS_PHONE_NUMBER_ID = os.getenv("ELEVENLABS_PHONE_NUMBER_ID", "")

# Voice Calling Settings
VOICE_DAILY_CALL_LIMIT = int(os.getenv("VOICE_DAILY_CALL_LIMIT", 40))
VOICE_HOT_LEAD_FIRST_TOUCH = os.getenv("VOICE_HOT_LEAD_FIRST_TOUCH", "true").lower() == "true"
VOICE_FALLBACK_AFTER_N_TEXTS = int(os.getenv("VOICE_FALLBACK_AFTER_N_TEXTS", 2))
VOICE_DRAIN_INTERVAL_SECONDS = int(os.getenv("VOICE_DRAIN_INTERVAL_SECONDS", 60))

# ── Agent Mode Toggle ───────────────────────────────────
# "both" = texts + calls (default)
# "text_only" = no voice calls, text everything
# "call_only" = no texts, call everything
AGENT_MODE = os.getenv("AGENT_MODE", "both").lower().strip()

# Tone override — "default" uses SYSTEM_BRAIN categories,
# "curiosity" forces all texts to curiosity/soft style (great for Sundays)
TONE_OVERRIDE = os.getenv("TONE_OVERRIDE", "default").lower().strip()

# Reply monitor — auto-detect and respond to incoming replies
REPLY_MONITOR = os.getenv("REPLY_MONITOR", "true").lower() == "true"

# Single list targeting — set to a smart list ID to ONLY work that list.
# Leave empty for normal multi-list rotation.
TARGET_LIST_OVERRIDE = os.getenv("TARGET_LIST_OVERRIDE", "").strip()

# ── Agent Identity ───────────────────────────────────────
AGENT_NAME = "Isaiah"
TEAM_NAME = "Brian Burds team"
FUB_PHONE = "(915) 974-3632"

# ── Texting Schedule (MST) ───────────────────────────────
TIMEZONE = os.getenv("TIMEZONE", "US/Mountain")
TEXTING_START_HOUR = int(os.getenv("TEXTING_START_HOUR", 8))
TEXTING_END_HOUR = int(os.getenv("TEXTING_END_HOUR", 20))
DAILY_TEXT_LIMIT = int(os.getenv("DAILY_TEXT_LIMIT", 200))

# How many contacts to fetch per list per cycle.
# Higher = more headroom for cooldown skips (200 is safe for FUB API).
FETCH_LIMIT_PER_LIST = int(os.getenv("FETCH_LIMIT_PER_LIST", 200))

# Pacing — random delay between texts to look human
MIN_SECONDS_BETWEEN_TEXTS = int(os.getenv("MIN_SECONDS_BETWEEN_TEXTS", 45))
MAX_SECONDS_BETWEEN_TEXTS = int(os.getenv("MAX_SECONDS_BETWEEN_TEXTS", 90))

# ── Source → Intro Mapping ───────────────────────────────
# Canonical table lives in system_brain.py so SYSTEM_BRAIN.md and the
# runtime can never drift. Re-exported here for backwards compatibility
# with any caller that imports from config.
from system_brain import (  # noqa: E402
    ZILLOW_SOURCE_KEYWORDS,
    get_intro,
)

# ── Skip Rules ───────────────────────────────────────────
# These are the ONLY reasons to skip a contact
TEAM_EMAIL_DOMAIN = "@brianburds.com"

SKIP_TAGS = [
    "dnc", "do not contact", "do not call"
]

def should_skip(contact: dict) -> tuple[bool, str]:
    """
    Returns (should_skip, reason).
    Only skip for: bad number, DNC, red/crossed-out, team member.
    NEVER skip (home) numbers — they could be mobile.
    NEVER skip 'not interested' — use curiosity approach.
    """
    # Check for team member
    emails = contact.get("emails", [])
    for email_obj in emails:
        email = email_obj.get("value", "") if isinstance(email_obj, dict) else str(email_obj)
        if TEAM_EMAIL_DOMAIN in email.lower():
            return True, "team_member"

    # Check tags for DNC
    tags = [t.lower() if isinstance(t, str) else t.get("name", "").lower()
            for t in contact.get("tags", [])]
    for skip_tag in SKIP_TAGS:
        if skip_tag in tags:
            return True, "dnc"

    # Check phone status
    phones = contact.get("phones", [])
    if not phones:
        return True, "no_phone"

    has_textable = False
    for phone in phones:
        phone_type = (phone.get("type", "") if isinstance(phone, dict) else "").lower()
        is_bad = phone.get("isBad", False) if isinstance(phone, dict) else False
        is_dnc = phone.get("isDnc", False) if isinstance(phone, dict) else False

        if is_bad:
            continue
        if is_dnc:
            continue

        # (home) numbers ARE textable — Day 1 lesson
        has_textable = True

    if not has_textable:
        return True, "bad_number"

    return False, ""

# ── Priority Lists (Smart List IDs or filter configs) ────
# These map to your FUB smart lists / filters
PRIORITY_LISTS = [
    {
        "name": "Sellers List",
        "smart_list_id": 69,
        "daily_budget": 80,
        "time_block": "morning",
        "description": "Core seller prospecting — Homebot flagged sellers"
    },
    {
        "name": "New Leads",
        "filter": {"lastActivity": "inquiry", "sort": "-created"},
        "daily_budget": 30,
        "time_block": "morning",
        "description": "Fresh leads — highest intent"
    },
    {
        "name": "Active On The Site",
        "filter": {"tag": "Active On The Site"},
        "daily_budget": 40,
        "time_block": "afternoon",
        "description": "Currently browsing properties"
    },
    {
        "name": "Active Within Month",
        "filter": {"tag": "Active Within Month"},
        "daily_budget": 20,
        "time_block": "afternoon",
        "description": "Recently active — still deciding"
    },
    {
        "name": "Buyers - Active",
        "filter": {"stage": "buyer", "sort": "-lastActivity"},
        "daily_budget": 20,
        "time_block": "evening",
        "description": "Active buyer leads"
    },
    {
        "name": "Sphere & Past Clients",
        "filter": {"stage": "past client"},
        "daily_budget": 10,
        "time_block": "evening",
        "description": "Referral network — sphere touches"
    },
]

# ── Time Block Definitions ───────────────────────────────
TIME_BLOCKS = {
    "morning":   (8, 12),    # 8 AM – 12 PM MST
    "afternoon": (12, 16),   # 12 PM – 4 PM MST
    "evening":   (16, 20),   # 4 PM – 8 PM MST
}

# ── Contact Status → Approach Mapping ────────────────────
# Determines which message style to use based on contact stage/tags
APPROACH_MAP = {
    "not interested":     "curiosity",
    "declined to sell":   "curiosity",
    "on hold":            "soft_checkin",
    "past client":        "sphere_touch",
    "closed":             "sphere_touch",
    "new lead":           "hospitality_intro",
    "active":             "hospitality_intro",
    "inquiry":            "hospitality_intro",
    "long term":          "long_term_nurture",
}

# ── Response Intent Categories ───────────────────────────
# The AI response handler classifies incoming replies into these
RESPONSE_INTENTS = {
    "interested":       "They want to know more → provide value, move toward appointment",
    "price_curious":    "They asked about value/price → offer CMA, move toward appointment",
    "not_interested":   "Politely declined → acknowledge, plant seed, move on",
    "already_sold":     "Already sold → congrats, ask for referrals",
    "has_agent":        "Working with someone → respect, leave door open",
    "wrong_number":     "Not the right person → apologize, update FUB",
    "angry_stop":       "Wants to be removed → apologize, add DNC tag",
    "question":         "Asked a question → answer helpfully, build rapport",
    "appointment_ready":"Ready to meet → book it immediately",
}
