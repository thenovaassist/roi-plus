"""
system_brain.py — Codified SYSTEM_BRAIN.md.

Single source of truth for the operational rules described in
SYSTEM_BRAIN.md (the prospecting agent's "brain"). Other modules
(decision_engine, voice_agent, message_composer, main) pull from here
so the document and the code can never drift apart.

What lives here:
  - 12 contact STATUS CATEGORIES (A through L) with detection signals
  - Channel decision tree (TEXT vs CALL vs BOTH)
  - Source → Intro mapping (Zillow vs Brian Burds team)
  - Per-category call instructions used by ElevenLabs payload
  - Helpers: classify_category, decide_channel, get_intro,
             build_call_instructions

Pure data + small helpers. No I/O, no network, no logging at import.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


# ─────────────────────────────────────────────────────────────
# Source → Intro mapping (full SYSTEM_BRAIN.md table)
# ─────────────────────────────────────────────────────────────

# If the source string contains any of these (case-insensitive)
# the lead came from Zillow and the intro is "Isaiah here with Zillow".
ZILLOW_SOURCE_KEYWORDS: tuple[str, ...] = (
    "zillow",
    "zillow.com",
    "zillow preferred",
    "zillow setmore",
    "zilliow",          # common typo present in real FUB data
)

# Anything else maps to "Isaiah with the Brian Burds team".
# These are listed for documentation / future routing — they all funnel
# into the team intro today, but isolating them here lets us add
# source-specific behavior later without grepping the codebase.
TEAM_SOURCE_KEYWORDS: tuple[str, ...] = (
    "realty.com",
    "home valuation",
    "soi",
    "soi billy setmore",
    "google ppc",
    "facebook",
    "attractroi",
    "buyer site",
    "seller site",
    "prime_seller_leads",
    "agent",
    "syndicate",
    "other",
)

ZILLOW_INTRO = "Isaiah here with Zillow"
TEAM_INTRO = "Isaiah with the Brian Burds team"


def get_intro(source: str | None) -> str:
    """Return the correct intro string for a given FUB source value."""
    src = (source or "").lower()
    for kw in ZILLOW_SOURCE_KEYWORDS:
        if kw in src:
            return ZILLOW_INTRO
    return TEAM_INTRO


def intro_type(source: str | None) -> str:
    """'zillow' or 'team' — used in voice payload."""
    return "zillow" if get_intro(source) == ZILLOW_INTRO else "team"


# ─────────────────────────────────────────────────────────────
# Status Categories (A–L)
# ─────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class StatusCategory:
    code: str            # "A" through "L"
    name: str            # human-readable
    call_approach: str   # tag for ElevenLabs payload
    text_approach: str   # tag for message composer
    channel_preference: str   # "text" | "call" | "both"
    urgency: str         # "high" | "medium" | "low"
    do_not_mention: tuple[str, ...] = field(default_factory=tuple)


CATEGORIES: dict[str, StatusCategory] = {
    "A": StatusCategory(
        code="A", name="Hot Seller",
        call_approach="full_nepq",
        text_approach="hospitality_intro",
        channel_preference="call",
        urgency="high",
    ),
    "B": StatusCategory(
        code="B", name="Not Interested / Declined",
        call_approach="curiosity_heavy",
        text_approach="curiosity",
        channel_preference="text",
        urgency="low",
    ),
    "C": StatusCategory(
        code="C", name="Past Client",
        call_approach="sphere_touch",
        text_approach="sphere_touch",
        channel_preference="text",
        urgency="low",
    ),
    "D": StatusCategory(
        code="D", name="On Hold / Long Timeline",
        call_approach="soft_checkin",
        text_approach="soft_checkin",
        channel_preference="text",
        urgency="low",
    ),
    "E": StatusCategory(
        code="E", name="Active Buyer / Browsing",
        call_approach="buyer_nepq",
        text_approach="buyer_active",
        channel_preference="call",
        urgency="high",
    ),
    "F": StatusCategory(
        code="F", name="New Lead / Fresh Inquiry",
        call_approach="full_nepq",
        text_approach="fresh_inquiry",
        channel_preference="both",
        urgency="high",
    ),
    "G": StatusCategory(
        code="G", name="Dormant / No Recent Activity",
        call_approach="honesty_opener",
        text_approach="hospitality_intro",
        channel_preference="text",
        urgency="medium",
    ),
    "H": StatusCategory(
        code="H", name="Downsizing",
        call_approach="downsizing_nepq",
        text_approach="downsizing",
        channel_preference="call",
        urgency="medium",
    ),
    "I": StatusCategory(
        code="I", name="Relocating",
        call_approach="relocation_nepq",
        text_approach="relocating",
        channel_preference="call",
        urgency="high",
    ),
    "J": StatusCategory(
        code="J", name="Divorce / Sensitive",
        call_approach="sensitive",
        text_approach="curiosity",
        channel_preference="text",
        urgency="low",
        do_not_mention=("divorce", "separation", "split"),
    ),
    "K": StatusCategory(
        code="K", name="Missed Call / Voicemail / Inbound",
        call_approach="callback",
        text_approach="voicemail_reference",
        channel_preference="call",
        urgency="high",
    ),
    "L": StatusCategory(
        code="L", name="Lost Deal",
        call_approach="rebuild_trust_nepq",
        text_approach="curiosity",
        channel_preference="text",
        urgency="medium",
    ),
}


def category(code: str) -> StatusCategory:
    """Get a category by code, defaulting to F (fresh inquiry) for unknowns."""
    return CATEGORIES.get((code or "").upper(), CATEGORIES["F"])


# ─────────────────────────────────────────────────────────────
# Category detection from a Lead-like object
# ─────────────────────────────────────────────────────────────

def _tags_lower(lead: Any) -> list[str]:
    return [(t or "").lower() for t in (getattr(lead, "tags", None) or [])]


def _ai(lead: Any) -> str:
    return (getattr(lead, "ai_summary", "") or "").lower()


def _stage(lead: Any) -> str:
    return (getattr(lead, "stage", "") or "").lower()


def _last_activity(lead: Any) -> str:
    return (getattr(lead, "last_activity", "") or "").lower()


def _timeframe(lead: Any) -> str:
    return (getattr(lead, "timeframe", "") or "").lower()


def _deals(lead: Any) -> list[dict]:
    return list(getattr(lead, "deals", None) or [])


def classify_category(lead: Any) -> str:
    """
    Walk SYSTEM_BRAIN.md categories A–L in priority order and return the
    first one that matches. Returns the category code ("A".."L"). Falls
    back to "F" (fresh inquiry / unclassified) when nothing matches.
    """
    ai = _ai(lead)
    tags = _tags_lower(lead)
    joined_tags = " | ".join(tags)
    stage = _stage(lead)
    last_act = _last_activity(lead)
    timeframe = _timeframe(lead)
    deals = _deals(lead)

    # K — Missed Call / Voicemail / Inbound (highest urgency)
    if any(s in last_act for s in ("missed call", "voicemail", "inbound call")) or \
       any("missed" in t and "call" in t for t in tags):
        return "K"

    # J — Divorce / sensitive — must run before generic motivation matches
    if "motivation divorce" in joined_tags or "divorce" in ai or "separation" in ai:
        return "J"

    # C — Past Client (closed, sphere)
    if "past client" in stage or "closed" in stage:
        return "C"
    for d in deals:
        d_stage = (d.get("stage") or "").lower() if isinstance(d, dict) else ""
        if "closed" in d_stage:
            return "C"

    # L — Lost Deal
    for d in deals:
        d_stage = (d.get("stage") or "").lower() if isinstance(d, dict) else ""
        if "lost" in d_stage:
            return "L"
    if "deal fell through" in ai or "listing expired" in ai:
        return "L"

    # B — Not Interested / Declined
    if "not interested" in tags or "not interested" in stage:
        return "B"
    if any(p in ai for p in ("not interested", "declined to sell", "not selling")):
        return "B"

    # H — Downsizing
    if "motivation downsizing" in joined_tags or "downsiz" in ai:
        return "H"

    # I — Relocating
    if "motivation relocating" in joined_tags or "relocat" in ai or "pcs" in ai:
        return "I"

    # E — Active Buyer / Browsing
    if any("appviewedproperty" in t or "active on" in t for t in tags):
        return "E"
    if "viewed" in last_act:
        return "E"

    # A — Hot Seller (Homebot flag, "likely to sell" tags, seller deals)
    if any("highly-likely" in t or "highly likely" in t for t in tags):
        return "A"
    if any("likely to sell" in t for t in tags):
        return "A"
    if any(p in ai for p in (
        "interested in selling", "wants to sell", "open to offers",
        "seeking cash buyer",
    )):
        return "A"

    # D — On Hold / Long Timeline
    if any(p in timeframe for p in ("no plans", "12+ months", "12 months")):
        return "D"
    if "on hold" in ai or "not ready yet" in ai or "nurture" in stage:
        return "D"

    # F — New Lead / Fresh Inquiry
    if "lead" in stage or "inquiry" in last_act:
        return "F"

    # G — Dormant (no recent activity, no clear motivation)
    return "G"


# ─────────────────────────────────────────────────────────────
# Channel decision tree (TEXT / CALL / BOTH)
# ─────────────────────────────────────────────────────────────

# Higher = preferred when budgets allow.
_CHANNEL_BY_CATEGORY: dict[str, str] = {c.code: c.channel_preference for c in CATEGORIES.values()}


def decide_channel(
    lead: Any,
    *,
    is_fresh_inquiry: bool = False,
    voice_available: bool = True,
) -> str:
    """
    Implement the SYSTEM_BRAIN channel decision tree. Returns one of
    'call', 'text', 'both'. Caller still applies its own budget/cooldown
    checks; this function only encodes the playbook preference.
    """
    cat_code = classify_category(lead)
    cat = CATEGORIES[cat_code]

    # K (missed call) and F (fresh inquiry under an hour) → call immediately
    if cat_code == "K":
        return "call" if voice_available else "text"
    if cat_code == "F" and is_fresh_inquiry:
        return "both" if voice_available else "text"

    # Sensitive — never voice-first
    if cat_code == "J":
        return "text"

    # Default to the category's preferred channel, downgrading 'call'/'both'
    # to 'text' if no voice agent is configured.
    pref = cat.channel_preference
    if not voice_available and pref in ("call", "both"):
        return "text"
    return pref


# ─────────────────────────────────────────────────────────────
# Per-category call instructions (for ElevenLabs payload)
# ─────────────────────────────────────────────────────────────

# These mirror the SYSTEM_BRAIN.md "instructions" block in the
# ElevenLabs payload schema. Each entry produces opening line,
# key NEPQ question, appointment angle, likely objection, and
# topics to avoid. The voice agent fills in {street}, {name}.
_INSTRUCTION_TEMPLATES: dict[str, dict[str, Any]] = {
    "A": {
        "opening": "hey {name}, this is Isaiah with the Brian Burds team. got a quick second?",
        "key_question": "if I could show you what your place on {street} would actually net you in today's market, would that be worth a 15-minute conversation?",
        "appointment_angle": "free in-home market analysis this week — 15 minutes, no obligation",
        "objection_prep": "price worry → 'thats why I want to run the numbers, no commitment'",
        "do_not_mention": (),
        "urgency_level": "high",
    },
    "B": {
        "opening": "hey {name}, Isaiah here. I know you werent looking to sell before, totally respect that. just had a quick question if you got a sec",
        "key_question": "if someone came to you with a number that genuinely surprised you for {street}, would you even consider it?",
        "appointment_angle": "informal walk-through to give you a real number",
        "objection_prep": "'still not interested' → 'totally fair, can I at least text you the comps?'",
        "do_not_mention": ("listing", "sell now"),
        "urgency_level": "low",
    },
    "C": {
        "opening": "hey {name}! its Isaiah, hope youre loving the place over on {street}",
        "key_question": "anyone in your circle thinking about buying or selling? I always take care of referrals personally",
        "appointment_angle": "coffee, no agenda — just checking in",
        "objection_prep": "'were good' → 'love that, just keep me in mind'",
        "do_not_mention": (),
        "urgency_level": "low",
    },
    "D": {
        "opening": "hey {name}, Isaiah checking in real quick. I know things were on hold",
        "key_question": "anything changed on your end since we last talked?",
        "appointment_angle": "quick market update call, no pressure",
        "objection_prep": "'still not ready' → 'totally fine, want me to keep you in the loop?'",
        "do_not_mention": ("urgency", "deadline"),
        "urgency_level": "low",
    },
    "E": {
        "opening": "hey {name}, Isaiah with the Brian Burds team. saw you were checking out some places",
        "key_question": "anything catch your eye? when can we get you out to actually walk through a few?",
        "appointment_angle": "in-person showing of 3-4 places this weekend",
        "objection_prep": "'just browsing' → 'cool, way different in person, lets at least see one'",
        "do_not_mention": (),
        "urgency_level": "high",
    },
    "F": {
        "opening": "hey {name}, this is Isaiah returning your inquiry. got a quick second?",
        "key_question": "what got you looking at real estate right now?",
        "appointment_angle": "discovery call to figure out the right next step",
        "objection_prep": "'just looking' → 'perfect, lets talk through what looking actually means'",
        "do_not_mention": (),
        "urgency_level": "high",
    },
    "G": {
        "opening": "hey {name}, Isaiah here. Ill be real with you, I think we dropped the ball following up",
        "key_question": "did you ever end up selling, or is it still on your mind?",
        "appointment_angle": "fresh market check-in, 15 minutes",
        "objection_prep": "'sold already' → 'congrats, anyone else you know that needs help?'",
        "do_not_mention": (),
        "urgency_level": "medium",
    },
    "H": {
        "opening": "hey {name}, Isaiah here. I know you were thinking about downsizing",
        "key_question": "have you seen what your place on {street} could go for right now?",
        "appointment_angle": "quick walk-through plus a target list of smaller homes",
        "objection_prep": "'too soon' → 'totally fair, the numbers might change your timing'",
        "do_not_mention": ("empty nest", "death"),
        "urgency_level": "medium",
    },
    "I": {
        "opening": "hey {name}, Isaiah here. I know a move is on the horizon for you",
        "key_question": "whats your timeline looking like? when do you need to be in the new spot by?",
        "appointment_angle": "relocation strategy session — sell timing + buy timing in one call",
        "objection_prep": "'dates not set' → 'thats exactly why we should talk now'",
        "do_not_mention": (),
        "urgency_level": "high",
    },
    "J": {
        "opening": "hey {name}, Isaiah with the Brian Burds team, hope youre doing well",
        "key_question": "if a fresh start was on the table, what would that look like for you?",
        "appointment_angle": "private conversation about options, completely confidential",
        "objection_prep": "any pushback → 'totally understand, no pressure at all'",
        "do_not_mention": ("divorce", "separation", "split", "ex"),
        "urgency_level": "low",
    },
    "K": {
        "opening": "hey {name}, Isaiah returning your call. saw you tried to reach us",
        "key_question": "whats going on, how can I help?",
        "appointment_angle": "whatever you needed — happy to set time today",
        "objection_prep": "'wrong number' → apologize and end',",
        "do_not_mention": (),
        "urgency_level": "high",
    },
    "L": {
        "opening": "hey {name}, Isaiah here. I know things didnt work out with the listing before",
        "key_question": "the markets shifted a lot since then — would it be worth seeing where your place sits today?",
        "appointment_angle": "fresh CMA to see if the numbers make sense now",
        "objection_prep": "'burned before' → 'completely get it, this is just info, no commitment'",
        "do_not_mention": ("previous agent",),
        "urgency_level": "medium",
    },
}


def build_call_instructions(lead: Any, personalization: dict | None = None) -> dict:
    """
    Build the SYSTEM_BRAIN.md "instructions" block for the ElevenLabs
    voice payload. Substitutes {name} and {street} from personalization.
    """
    p = personalization or {}
    name = p.get("name") or getattr(lead, "first_name", "") or "there"
    street = p.get("street") or getattr(lead, "street_name", "") or ""
    cat_code = p.get("category") or classify_category(lead)
    template = _INSTRUCTION_TEMPLATES.get(cat_code, _INSTRUCTION_TEMPLATES["F"])

    def fill(text: str) -> str:
        return text.format(name=name, street=street or "your area")

    return {
        "opening": fill(template["opening"]),
        "key_question": fill(template["key_question"]),
        "appointment_angle": fill(template["appointment_angle"]),
        "objection_prep": template["objection_prep"],
        "do_not_mention": list(template.get("do_not_mention") or ()),
        "urgency_level": template["urgency_level"],
    }


# ─────────────────────────────────────────────────────────────
# Personalization helpers — pull "intelligence" fields off a lead
# ─────────────────────────────────────────────────────────────

def extract_intelligence(lead: Any) -> dict:
    """
    Build the "intelligence" block from SYSTEM_BRAIN.md (the rich context
    payload the ElevenLabs voice agent receives). Pulls everything we know
    from the FUB lead record. Missing fields default to None / empty.
    """
    deals = _deals(lead)
    deal_stages = [(d.get("stage") or "").lower() for d in deals if isinstance(d, dict)]
    if any("lost" in s for s in deal_stages):
        deal_history = "lost"
    elif any("closed" in s for s in deal_stages):
        deal_history = "closed"
    elif any(s for s in deal_stages):
        deal_history = "active"
    else:
        deal_history = "none"

    deal_amount = None
    for d in deals:
        if isinstance(d, dict) and d.get("price"):
            deal_amount = d["price"]
            break

    tags = _tags_lower(lead)
    joined = " | ".join(tags)
    if "highly-likely" in joined or "highly likely" in joined:
        homebot = "highly_likely"
    elif "likely to sell" in joined:
        homebot = "likely_to_sell"
    else:
        homebot = "none"

    last_act = _last_activity(lead)
    missed_call = "missed call" in last_act or any("missed" in t and "call" in t for t in tags)
    voicemail = "voicemail" in last_act

    motivations: list[str] = []
    for tag in tags:
        if "downsiz" in tag:
            motivations.append("downsizing")
        elif "relocat" in tag:
            motivations.append("relocating")
        elif "divorce" in tag:
            motivations.append("life_change")
        elif "off-market" in tag or "off market" in tag:
            motivations.append("off_market")
        elif "cash" in tag:
            motivations.append("cash_buyer_interest")
    motivation = motivations[0] if motivations else "none"

    return {
        "ai_summary": getattr(lead, "ai_summary", "") or "",
        "motivation": motivation,
        "motivations_all": motivations,
        "price_expectation": getattr(lead, "price", None),
        "timeframe": getattr(lead, "timeframe", "") or None,
        "deal_history": deal_history,
        "deal_amount": deal_amount,
        "homebot_flag": homebot,
        "missed_call": bool(missed_call),
        "voicemail": bool(voicemail),
        "text_count": (getattr(lead, "custom_fields", {}) or {}).get("textCount") or 0,
        "call_count": (getattr(lead, "custom_fields", {}) or {}).get("callCount") or 0,
        "last_communication": str(getattr(lead, "last_communication_date", "") or ""),
        "key_detail": _key_detail(lead),
    }


def _key_detail(lead: Any) -> str:
    """The single most important personalization signal for this lead."""
    ai = (getattr(lead, "ai_summary", "") or "").strip()
    if ai:
        # Cap to ~120 chars so it stays prompt-friendly
        return ai[:120]
    tags = _tags_lower(lead)
    if any("highly-likely" in t for t in tags):
        return "Homebot flagged highly likely to sell"
    if any("active on" in t for t in tags):
        return "Currently browsing properties on the website"
    if getattr(lead, "street_name", ""):
        return f"Lives on {lead.street_name}"
    return ""
