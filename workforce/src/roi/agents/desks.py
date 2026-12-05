"""Lens, Loop, Commons, Studio: capture buying or selling intent from a comment or DM as a sourced lead.

A desk never replies where another responder owns the inbox, never asks for contact details in public, and only
creates a CRM lead when the person gave a phone number themselves and agreed to be contacted on it."""
from __future__ import annotations

import re

from .. import work
from . import critic

PHONE = re.compile(r"(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}")


def capture(ctx, platform: str, handle: str, text: str, post_ref: str | None = None, public: bool = False,
            agreed_to_text: bool = False) -> dict:
    p = ctx.policy
    agent = (p.get("desks.platform_agent") or {}).get(platform)
    if not agent:
        return {"status": "blocked", "reason_codes": ["UNKNOWN_PLATFORM"]}
    body, low, reasons = (text or "").strip(), (text or "").lower(), []
    if not handle or not body:
        return {"status": "insufficient_data", "reason_codes": ["MISSING_HANDLE_OR_TEXT"]}
    intent = "high" if any(w in low for w in p.get("desks.high_intent_words", [])) else "low"
    has_agent = bool(re.search(r"\b(my|our) (agent|realtor)\b|\bya tengo agente\b", low))
    key = (p.get("desks.responder_key") or {}).get(platform)
    responder = p.get("social." + key, "human") if key else "sofia"   # no other responder is set for this platform
    reply = None
    if has_agent:
        reasons.append("HAS_AGENT")           # acquisition pauses on every channel
    elif responder != "sofia":
        reasons.append("EXTERNAL_RESPONDER")  # another responder owns this inbox: ROI stays out of it
    else:
        fallback = ("Thanks for reaching out. Want me to check showing times, or are you comparing a few places?"
                    if intent == "high" else "Thanks for the comment. What would be most useful to know?")
        reply = work.draft(ctx, agent, "Reply to a social message in the team's brand voice. Give what was asked, then one "
                           "next-step question. Never ask for contact details in a public comment.",
                           f"platform={platform}\npublic={public}\nmessage={body}", fallback)
        if critic.check(ctx, reply)["verdict"] != "pass":
            reply, _ = None, reasons.append("REPLY_FAILED_CRITIC")
    phone = PHONE.search(body)
    lead_event = None
    if phone and public:
        reasons.append("PHONE_IN_PUBLIC_COMMENT")   # never harvested from a public comment
    elif phone and agreed_to_text and not has_agent:
        lead_event = ctx.db.emit(ctx.now, "lead.created", None, {"contact": {
            "first_name": handle.lstrip("@"), "phone": phone.group(0), "source": f"social:{platform}",
            "consent_sms": 1}, "channel": "sms"}, priority=1)
    elif phone:
        reasons.append("NO_PERMISSION_TO_TEXT")
    item = work.file(ctx, agent, "social_lead", {
        "platform": platform, "handle": handle, "message": body, "post_ref": post_ref, "intent": intent,
        "source_label": f"social:{platform}:{post_ref or 'direct'}", "reply_draft": reply, "lead_event": lead_event,
        "represented": has_agent}, "done" if has_agent else "needs_review", reasons,
        subject=f"{platform}:{handle.lower()}", dedupe=None if has_agent else f"{platform}:{handle.lower()}")
    ctx.say(agent, f"{platform} message from {handle}: intent {intent}, {item['status']}")
    return item
