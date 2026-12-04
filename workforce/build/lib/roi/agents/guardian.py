"""02 Guardian: deterministic ALLOW / DENY / REVIEW on every proposed outside effect."""
from __future__ import annotations

import re
from datetime import timedelta

from ..util import in_window, iso, parse, minutes_between

CAPS = {
    "sofia": {"client_message"},
    "pulse": {"client_message"},
    "baton": {"agent_alert", "fub_note", "fub_task", "fub_assign"},
    "booker": {"calendar_hold"},
    "nova": {"fub_note"},
    "maestro": set(),
}
CLIENT_CAPS = {"client_message"}
PROACTIVE_KINDS = {"connect", "cadence", "nurture", "reactivation"}

BANNED = ["dream home awaits", "make your dreams a reality", "what's stopping you", "boasts",
          "prime community", "screams elegance", "backyard oasis", "in today's competitive market",
          "trusted advisor", "don't miss this opportunity", "great time to buy", "act now",
          "just checking in", "game-changer", "level up"]
ADVICE = re.compile(r"\b(you('ll| will)? qualify|pre-?approved for|your (monthly )?payment (would|will) be|interest rate (is|will)|"
                    r"you should (sign|offer|counter)|the contract (says|means)|legally)\b", re.I)


def _hard_denies(ctx, agent, capability, contact, payload) -> list[str]:
    db, p, now = ctx.db, ctx.policy, ctx.now
    r = []
    if db.switch_active("global", "*"):
        r.append("KILL_SWITCH_GLOBAL")
    if db.switch_active("capability", capability):
        r.append("KILL_SWITCH_CAPABILITY")
    if db.switch_active("agent", agent):
        r.append("KILL_SWITCH_AGENT")
    if capability not in CAPS.get(agent, set()):
        r.append("CAPABILITY_NOT_ALLOWED")
    if contact and db.switch_active("contact", contact["id"]):
        r.append("KILL_SWITCH_CONTACT")

    if capability in CLIENT_CAPS:
        if not contact:
            r.append("NO_CONTACT")
            return r
        if contact["suppressed"]:
            r.append("SUPPRESSED")
        pu = parse(contact["paused_until"])
        if pu and pu > now:
            r.append("HUMAN_TAKEOVER")
        channel = payload.get("channel", "sms")
        if channel == "sms" and not contact["consent_sms"]:
            r.append("NO_SMS_CONSENT")
        if channel == "sms" and not contact["phone"]:
            r.append("NO_PHONE")
        # contact hours: replies to a client message in the last 24h use the reply window
        li = parse(contact["last_inbound_at"])
        replying = li and minutes_between(li, now) <= 24 * 60
        win = p.get("contact_hours.replies_to_client_initiated") if replying else p.get("contact_hours.proactive_outreach")
        if not in_window(now, p.tz, win):
            r.append("OUTSIDE_CONTACT_HOURS")
        # frequency caps apply to proactive outreach
        kind = payload.get("kind", "reply")
        if kind in PROACTIVE_KINDS:
            r += _caps(ctx, contact["id"])
        if kind == "holding":
            prior = db.one("SELECT 1 FROM outbox o JOIN proposals pr ON pr.id=o.proposal_id WHERE o.contact_id=? "
                           "AND o.capability='client_message' AND pr.payload LIKE '%\"kind\": \"holding\"%' "
                           "AND pr.payload LIKE ?", (contact["id"], f"%{payload.get('handoff_id','')}%"))
            if prior:
                r.append("DUPLICATE_HOLDING_MESSAGE")
        if ctx.policy.mode in ("limited_live", "live") and p.get("consent.ai_disclosure") == "REQUIRED_DECISION":
            r.append("LIVE_GATE_AI_DISCLOSURE_UNSET")

    if capability == "agent_alert" and not payload.get("critical"):
        if not in_window(now, p.tz, p.get("contact_hours.agent_alerts")):
            r.append("OUTSIDE_AGENT_ALERT_HOURS")
    return r


def _caps(ctx, contact_id) -> list[str]:
    db, p, now = ctx.db, ctx.policy, ctx.now
    sent = db.q("SELECT o.at FROM outbox o JOIN proposals pr ON pr.id=o.proposal_id WHERE o.contact_id=? AND "
                "o.capability='client_message' AND o.status IN ('sent','shadow_sent') AND "
                "(pr.payload LIKE '%\"kind\": \"connect\"%' OR pr.payload LIKE '%\"kind\": \"cadence\"%' OR "
                "pr.payload LIKE '%\"kind\": \"nurture\"%' OR pr.payload LIKE '%\"kind\": \"reactivation\"%')",
                (contact_id,))
    times = [parse(s["at"]) for s in sent]
    r = []
    if sum(1 for t in times if now - t < timedelta(days=1)) >= p.get("frequency_caps.per_day", 1):
        r.append("CAP_PER_DAY")
    if sum(1 for t in times if now - t < timedelta(days=7)) >= p.get("frequency_caps.per_rolling_7_days", 3):
        r.append("CAP_7_DAYS")
    if sum(1 for t in times if now - t < timedelta(days=30)) >= p.get("frequency_caps.per_rolling_30_days", 8):
        r.append("CAP_30_DAYS")
    gap = p.get("frequency_caps.min_minutes_between_automated", 240)
    if times and minutes_between(max(times), now) < gap:
        r.append("CAP_MIN_GAP")
    return r


def content_review(ctx, text: str) -> list[str]:
    r = []
    low = text.lower()
    if text.count("?") > ctx.policy.get("sofia.questions_per_message", 1):
        r.append("MORE_THAN_ONE_QUESTION")
    if len(text) > ctx.policy.get("sofia.sms_max_chars", 320):
        r.append("TOO_LONG")
    if "\u2014" in text:
        r.append("EM_DASH")
    if any(b in low for b in BANNED):
        r.append("BANNED_PHRASE")
    if ADVICE.search(text):
        r.append("LICENSED_ADVICE")
    return r


def preflight(ctx, contact_id, kind="cadence") -> list[str]:
    """Cheap check before an agent bothers drafting: would a proactive client text be hard-denied right now?"""
    return _hard_denies(ctx, "sofia", "client_message", ctx.db.contact(contact_id), {"kind": kind, "channel": "sms"})


def decide(ctx, agent, capability, contact_id, payload):
    contact = ctx.db.contact(contact_id) if contact_id else None
    hard = _hard_denies(ctx, agent, capability, contact, payload)
    if hard:
        return "DENY", hard
    if capability in CLIENT_CAPS:
        rev = content_review(ctx, payload.get("text", ""))
        if rev:
            return "REVIEW", rev
        if ctx.policy.mode == "draft_only":
            return "REVIEW", ["DRAFT_ONLY_MODE"]
    return "ALLOW", []


def suppress(ctx, contact_id, reason: str):
    """Opt-out: suppression takes effect immediately and every queued item for the contact is cancelled."""
    ctx.db.update_contact(contact_id, suppressed=1)
    ctx.db.x("UPDATE events SET status='cancelled' WHERE contact_id=? AND status='pending'", (contact_id,))
    ctx.db.x("UPDATE handoffs SET state='closed', disposition='do_not_contact' WHERE contact_id=? AND state NOT IN ('closed')",
             (contact_id,))
    ctx.db.audit(ctx.now, "guardian", "SUPPRESS", contact_id, None, reason=reason)
    ctx.say("guardian", f"Suppressed ({reason}). All automation stopped for this contact.", contact_id)
