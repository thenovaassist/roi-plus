"""02 Guardian: deterministic ALLOW / DENY / REVIEW on every proposed outside effect."""
from __future__ import annotations

import re
from datetime import timedelta

from ..util import in_window, iso, parse, minutes_between

CAPS = {
    "sofia": {"client_message"},
    "pulse": {"client_message"},
    "baton": {"agent_alert", "crm_note", "crm_task", "crm_assign"},
    "booker": {"calendar_hold", "crm_appointment"},
    "nova": {"crm_note"},
    "insight": {"agent_alert"},
    "scout": {"agent_email", "client_email"},
    "ledger": {"agent_alert"},     # oversight: reports to Chato only
    "monitor": {"agent_alert"},
    "coach": {"agent_alert"},
    "maestro": set(),
    # Draft-only agents: they file work items for a person and can cause no outside effect at all.
    **{a: set() for a in ("prism", "radar", "lens", "loop", "commons", "studio", "critic", "ranger", "dialer", "anchor",
                          "quill", "compass", "apex", "forge", "beacon", "signal", "tempo", "spend")},
}
CLIENT_CAPS = {"client_message"}
PROACTIVE_KINDS = {"connect", "cadence", "nurture", "reactivation", "outreach", "check_in"}
FIRST_TEXT_KINDS = {"connect", "outreach", "check_in"}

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
        # Consent: automated proactive texts need recorded consent. Answering a client who texted us in the
        # last 24 hours (a reply, a holding message, slots, the AI answer) does not.
        li_c = parse(contact["last_inbound_at"])
        # A first text ("connect") right after the client wrote in is an answer too; outreach, cadence and
        # nurture never are.
        answering = li_c and minutes_between(li_c, now) <= 24 * 60 and \
            payload.get("kind", "reply") not in (PROACTIVE_KINDS - {"connect"})
        if channel == "sms" and not has_consent(ctx, contact) and not answering:
            r.append("NO_SMS_CONSENT")
        if channel == "sms" and not contact["phone"]:
            r.append("NO_PHONE")
        from . import compliance
        r += compliance.deterministic(ctx, contact, payload)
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
        if ctx.policy.mode in ("limited_live", "live") and capability in (p.get("courier.live_capabilities") or []):
            if p.get("consent.ai_disclosure") in (None, "REQUIRED_DECISION"):
                r.append("LIVE_GATE_AI_DISCLOSURE_UNSET")
            if not p.get("consent.broker_name"):
                r.append("LIVE_GATE_BROKER_NAME_UNSET")  # TREC: the broker's name goes in client texts

    if capability in ("agent_email", "client_email"):
        to = (payload.get("to") or "").strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", to):
            r.append("BAD_EMAIL_ADDRESS")
        if capability == "agent_email" and to != (payload.get("requester_email") or "").strip().lower():
            r.append("AGENT_EMAIL_NOT_TO_REQUESTER")   # the agent's copy only ever goes to the agent who asked
        if capability == "client_email":
            if not payload.get("confirmed_by"):
                r.append("CLIENT_EMAIL_NOT_CONFIRMED")  # a client gets an email only when their agent asked for it
            if contact and contact["suppressed"]:
                r.append("SUPPRESSED")
            if contact and db.switch_active("contact", contact["id"]):
                r.append("KILL_SWITCH_CONTACT")
            text = payload.get("text", "")
            if "\u2014" in text or "\u2014" in payload.get("subject", ""):
                r.append("EM_DASH")
            if ADVICE.search(text) or any(b in text.lower() for b in BANNED):
                r.append("CONTENT_NOT_ALLOWED")
        if ctx.policy.mode in ("limited_live", "live") and capability in (p.get("courier.live_capabilities") or []) \
                and not p.get("courier.email.from"):
            r.append("LIVE_GATE_EMAIL_FROM_UNSET")

    if capability == "crm_appointment":
        # A CRM can contact the client on its own (FUB's invitation emails and reminder texts).
        if payload.get("send_invitation") and not p.get("booker.crm_send_invitation"):
            r.append("CRM_INVITATION_WOULD_CONTACT_CLIENT")
        if payload.get("invite_client") and not p.get("booker.crm_invite_client"):
            r.append("CRM_CLIENT_INVITE_NOT_ALLOWED")
        if not payload.get("user_ids"):
            r.append("NO_AGENT_ON_APPOINTMENT")
        if not payload.get("agent_confirmed") and payload.get("availability") == "agent_confirm":
            r.append("TIME_NOT_CONFIRMED_BY_AGENT")

    if capability == "agent_alert" and not payload.get("critical"):
        if not in_window(now, p.tz, p.get("contact_hours.agent_alerts")):
            r.append("OUTSIDE_AGENT_ALERT_HOURS")
    return r


def has_consent(ctx, contact) -> bool:
    """May ROI send this contact an automated proactive text?

    consent.mode: recorded (default): only a recorded consent (form checkbox, CRM consent tag, broker-confirmed source).
                  inquiry_window (needs the attorney's written OK): also a lead who inquired with the team inside
                  consent.inquiry_days, or a past client inside consent.past_client_days of the last activity."""
    if contact["consent_sms"]:
        return True
    from .compliance import consent_on_file
    if consent_on_file(ctx, contact):   # the consent table: source, date, scope
        return True
    p, now = ctx.policy, ctx.now
    if p.get("consent.mode", "recorded") != "inquiry_window":
        return False
    days = p.get("consent.inquiry_days", 90)
    for col in ("created_at", "last_inbound_at"):
        t = parse(contact[col])
        if t and t > now - timedelta(days=days):
            return True
    stages = {x.lower() for x in (p.get("consent.past_client_stages") or [])}
    last = parse(contact["last_human_activity_at"])
    if (contact["stage"] or "").lower() in stages and last and last > now - timedelta(days=p.get("consent.past_client_days", 540)):
        return True
    return False


def _caps(ctx, contact_id) -> list[str]:
    db, p, now = ctx.db, ctx.policy, ctx.now
    sent = db.q("SELECT o.at FROM outbox o JOIN proposals pr ON pr.id=o.proposal_id WHERE o.contact_id=? AND "
                "o.capability='client_message' AND o.status IN ('sent','shadow_sent') AND "
                "(pr.payload LIKE '%\"kind\": \"connect\"%' OR pr.payload LIKE '%\"kind\": \"cadence\"%' OR "
                "pr.payload LIKE '%\"kind\": \"nurture\"%' OR pr.payload LIKE '%\"kind\": \"reactivation\"%' OR "
                "pr.payload LIKE '%\"kind\": \"outreach\"%' OR pr.payload LIKE '%\"kind\": \"check_in\"%')",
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


def disclosure_review(ctx, payload: dict) -> list[str]:
    """The approved first text must say Sofia is AI, name the team (and broker once set) and give the opt-out."""
    from .sofia import disclosure_mode
    p, text = ctx.policy, payload.get("text", "")
    if payload.get("kind") not in FIRST_TEXT_KINDS or disclosure_mode(ctx) not in ("first_message", "on_request"):
        return []
    r = []
    if disclosure_mode(ctx) == "first_message" and not re.search(r"\b(AI|IA)\b", text):
        r.append("MISSING_AI_DISCLOSURE")
    if p.get("tenant.team_name", "") not in text:
        r.append("MISSING_TEAM_NAME")
    if p.get("consent.broker_name") and p.get("consent.broker_name") not in text:
        r.append("MISSING_BROKER_NAME")
    if "STOP" not in text:
        r.append("MISSING_OPT_OUT")
    return r


def content_review(ctx, text: str, kind: str | None = None) -> list[str]:
    from ..providers.twilio import segments
    r = []
    low = text.lower()
    limit = ctx.policy.get("sofia.max_segments_first_text", 4) if kind in FIRST_TEXT_KINDS else ctx.policy.get("sofia.max_segments", 3)
    if segments(text) > limit:
        r.append("TOO_MANY_SEGMENTS")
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


def decide(ctx, agent, capability, contact_id, payload, proposal_id=None):
    contact = ctx.db.contact(contact_id) if contact_id else None
    decision, reasons, hint = _decide(ctx, agent, capability, contact, payload)
    if capability in CLIENT_CAPS:  # every lead-message decision is logged by the compliance gate, PASS or BLOCK
        from . import compliance
        compliance.log(ctx, contact_id, proposal_id, "PASS" if decision == "ALLOW" else "BLOCK", reasons, hint,
                       payload.get("text"))
    return decision, reasons


def _decide(ctx, agent, capability, contact, payload):
    hard = _hard_denies(ctx, agent, capability, contact, payload)
    if hard:
        return "DENY", hard, None
    if capability in CLIENT_CAPS:
        rev = content_review(ctx, payload.get("text", ""), payload.get("kind")) + disclosure_review(ctx, payload)
        if rev:
            return "REVIEW", rev, None
        from . import compliance
        mr = compliance.model_review(ctx, contact, payload)
        if mr and str(mr.get("decision", "")).upper() == "BLOCK":
            return "REVIEW", ["COMPLIANCE_REVIEW_BLOCK"] + [str(x)[:80] for x in (mr.get("reasons") or [])][:3], mr.get("fix_hint")
        if ctx.policy.mode == "draft_only":
            return "REVIEW", ["DRAFT_ONLY_MODE"], None
        if ctx.policy.get("consent.ai_disclosure") == "human_approved_only":
            return "REVIEW", ["HUMAN_APPROVAL_REQUIRED"], None
    return "ALLOW", [], None


def suppress(ctx, contact_id, reason: str):
    """Opt-out: suppression takes effect immediately and every queued item for the contact is cancelled."""
    ctx.db.update_contact(contact_id, suppressed=1)
    c = ctx.db.contact(contact_id)
    if c and c["phone"]:  # suppressed for every team, not just this one
        from .compliance import suppress_number
        suppress_number(ctx, c["phone"], "opt_out" if "opt" in reason.lower() or "stop" in reason.lower() else reason)
    ctx.db.x("UPDATE events SET status='cancelled' WHERE contact_id=? AND status='pending'", (contact_id,))
    ctx.db.x("UPDATE handoffs SET state='closed', disposition='do_not_contact' WHERE contact_id=? AND state NOT IN ('closed')",
             (contact_id,))
    ctx.db.audit(ctx.now, "guardian", "SUPPRESS", contact_id, None, reason=reason)
    ctx.say("guardian", f"Suppressed ({reason}). All automation stopped for this contact.", contact_id)
