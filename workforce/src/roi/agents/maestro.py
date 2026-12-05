"""01 Maestro: takes events in priority order, routes them to the right agent, runs timers.
Processes one event at a time, so one contact never has two jobs running at once."""
from __future__ import annotations

import re
from datetime import timedelta

from ..util import iso, loads, minutes_between, next_window_start, parse
from . import atlas, baton, booker, guardian, nova, pulse, sofia

PRIORITY = {"message.inbound": 1, "human.activity": 0, "agent.accept": 1, "lead.created": 1,
            "disposition": 2, "fub.person": 4, "cma.requested": 2, "cma.send": 2, "send.retry": 1}


def is_opt_out(ctx, body: str) -> bool:
    norm = re.sub(r"[^\w\s'ÁÉÍÓÚÑáéíóúñ]", "", body).strip().upper()
    kws = [k.upper() for k in ctx.policy.get("consent.opt_out_keywords", [])]
    if norm in kws:
        return True
    multi = [k for k in kws if " " in k]
    return any(k in norm for k in multi) or norm.startswith("STOP ") or norm.startswith("ALTO ")


def handle(ctx, ev: dict):
    t, cid, pl = ev["type"], ev["contact_id"], loads(ev["payload"]) or {}
    if t == "fub.person":
        # Phase 1: imported FUB records are scored, never contacted (no history imported yet).
        cid = atlas.upsert_contact(ctx, pl.get("contact", {}))
        nova.run(ctx, cid)
        return cid
    if t == "lead.created":
        cid = atlas.upsert_contact(ctx, pl.get("contact", {}))
        msg = pl.get("message")
        if msg:
            _inbound(ctx, cid, msg, pl.get("channel", "sms"), ev["trace_id"])
        else:
            _route(ctx, cid, None, ev["trace_id"])
    elif t == "message.inbound":
        _inbound(ctx, cid, pl["body"], pl.get("channel", "sms"), ev["trace_id"])
    elif t == "human.activity":
        pause = ctx.policy.get("baton.human_takeover_pause_hours", 72)
        ctx.db.update_contact(cid, last_human_activity_at=iso(ctx.now), paused_until=iso(ctx.now + timedelta(hours=pause)))
        ctx.say("maestro", f"Human {pl.get('kind', 'activity')} by {pl.get('agent', '?')}: automation paused {pause} h", cid)
        if pl.get("kind") == "call":
            baton.first_call(ctx, cid)
    elif t == "agent.accept":
        baton.accept(ctx, pl["handoff_id"], pl["agent"])
    elif t == "disposition":
        baton.set_disposition(ctx, cid, pl["disposition"])
    elif t == "send.retry":  # a client text failed once; the router tries one more time
        from .. import send_router
        send_router.retry(ctx, pl["outbox_id"], pl["proposal_id"])
    elif t == "cma.requested":
        from . import cma
        cma.build(ctx, pl["report_id"])
    elif t == "cma.send":  # the agent asked to send an existing CMA to clients
        from . import cma
        cma.deliver(ctx, pl["report_id"], pl.get("client_emails") or [], pl.get("confirmed_by"))
    else:
        ctx.say("maestro", f"Unknown event type {t}; sent to review", cid)
    return cid


def _inbound(ctx, cid, body, channel, trace_id):
    db = ctx.db
    db.add_message(ctx.now, cid, "in", channel, "client", body)
    db.update_contact(cid, last_inbound_at=iso(ctx.now), unanswered=0)
    if is_opt_out(ctx, body):
        guardian.suppress(ctx, cid, "OPT_OUT_KEYWORD")
        return
    _route(ctx, cid, body, trace_id)


def _route(ctx, cid, text, trace_id):
    db = ctx.db
    out = nova.run(ctx, cid, text)
    c = db.contact(cid)
    if out["temperature"] == "SUPPRESSED":
        return
    open_h = db.one("SELECT * FROM handoffs WHERE contact_id=? AND state IN ('queued','rotating','escalated','accepted')", (cid,))
    pu = parse(c["paused_until"])
    if (pu and pu > ctx.now) or (open_h and open_h["state"] == "accepted"):
        ctx.say("maestro", "A human owns this conversation; Sofia stays quiet and the owner is notified of the new message", cid)
        return
    if open_h:
        ctx.say("maestro", "Handoff already rotating; new message added to the brief", cid)
        return
    if text and sofia.is_bot_question(text):
        sofia.send(ctx, cid, "ai_answer", trace_id=trace_id)  # always truthful, approved wording
        return
    if out["handoff_reasons"] or out["temperature"] == "HOT":
        reason = (out["handoff_reasons"] or out["reasons"])[0]
        baton.start(ctx, cid, reason, trace_id)
        return
    if text and sofia.wants_appointment(ctx, cid, text):
        booker.offer(ctx, cid, "buyer_consult", trace_id)
        return
    sent_before = db.one("SELECT 1 FROM messages WHERE contact_id=? AND direction='out'", (cid,))
    cadence = ctx.policy.get("sofia.new_lead_cadence_days")
    if out["temperature"] == "WARM":
        if not sent_before:
            sofia.send(ctx, cid, "connect", out["next_best_question"],
                       extra={"topic": _topic(c)}, trace_id=trace_id)
            db.update_contact(cid, cadence_step=1, next_cadence_at=iso(parse(c["created_at"]) + timedelta(days=cadence[1])))
        elif text:
            sofia.send(ctx, cid, "reply", out["next_best_question"], trace_id=trace_id)
            db.update_contact(cid, next_cadence_at=iso(ctx.now + timedelta(days=1)))
    elif out["temperature"] == "NURTURE":
        if text:
            sofia.send(ctx, cid, "reply", out["next_best_question"], trace_id=trace_id)
        pulse.schedule(ctx, cid)


def _topic(c) -> str:
    src = (c["source"] or "").lower()
    es = c["language"] == "es"
    if "instagram" in src or "facebook" in src or "tiktok" in src:
        return "the home from the video" if not es else "la casa del video"
    if c["inquiry_type"] == "seller_form":
        return "selling your home" if not es else "vender tu casa"
    return "finding a home" if not es else "encontrar casa"


def tick(ctx):
    """Timers: Baton rotation, Sofia cadence, Pulse check-ins.
    Each contact is locked while its timer runs, so a worker handling that contact's
    new message at the same moment never collides with the scheduler."""
    db = ctx.db
    baton.tick(ctx)
    cadence = ctx.policy.get("sofia.new_lead_cadence_days")
    for c in db.q("SELECT * FROM contacts WHERE organization_id=? AND suppressed=0 AND temperature='WARM' AND next_cadence_at IS NOT NULL "
                  "AND next_cadence_at<=?", (db.tenant, iso(ctx.now))):
        with db.contact_lock(c["id"]) as ok:
            fresh = db.contact(c["id"]) if ok else None  # re-read under the lock: another worker may have moved it
            if fresh and _due(ctx, fresh, "next_cadence_at"):
                _cadence_one(ctx, fresh, cadence)
    for c in pulse.due(ctx):
        with db.contact_lock(c["id"]) as ok:
            fresh = db.contact(c["id"]) if ok else None
            if fresh and _due(ctx, fresh, "next_check_at"):
                _pulse_one(ctx, fresh)


def _due(ctx, c, col) -> bool:
    at = parse(c[col])
    return bool(at and at <= ctx.now and not c["suppressed"])


def _cadence_one(ctx, c, cadence):
    db = ctx.db
    if _busy(ctx, c):
        return
    step = c["cadence_step"] or 1
    if step >= len(cadence):
        db.update_contact(c["id"], temperature="NURTURE", next_cadence_at=None)
        ctx.say("sofia", f"New-lead cadence finished ({len(cadence)} touches, no reply). Handing to Pulse.", c["id"])
        pulse.schedule(ctx, c["id"])
        return
    pre = guardian.preflight(ctx, c["id"], "cadence")
    if pre:
        if any(r.startswith("CAP") for r in pre):
            wait_until = ctx.now + timedelta(days=1)
        elif "OUTSIDE_CONTACT_HOURS" in pre:
            wait_until = next_window_start(ctx.now, ctx.policy.tz, ctx.policy.get("contact_hours.proactive_outreach"))
        else:
            return  # suppressed, paused, no consent: nothing to schedule
        db.update_contact(c["id"], next_cadence_at=iso(max(wait_until, ctx.now + timedelta(minutes=1))))
        return
    nbq = nova.run(ctx, c["id"])["next_best_question"]
    outs = [m for m in db.messages(c["id"], 4) if m["direction"] == "out"]
    variant = step + 1 if outs and nbq in outs[-1]["body"] else step
    res = sofia.send(ctx, c["id"], "cadence", nbq, extra={"step": step, "variant": variant})
    nxt = parse(c["created_at"]) + timedelta(days=cadence[step + 1]) if step + 1 < len(cadence) else ctx.now + timedelta(days=1)
    nxt = max(nxt, ctx.now + timedelta(hours=4))
    db.update_contact(c["id"], cadence_step=step + 1, unanswered=(c["unanswered"] or 0) + 1, next_cadence_at=iso(nxt))


def _pulse_one(ctx, c):
    db = ctx.db
    if _busy(ctx, c):
        return
    reason = pulse.reason_for(ctx, c)
    if reason:
        sofia.send(ctx, c["id"], "nurture", extra={"reason": reason})
        db.update_contact(c["id"], unanswered=(c["unanswered"] or 0) + 1)
    else:
        ctx.say("pulse", "Check-in due but no value-first reason; skipping (no 'just checking in')", c["id"])
    pulse.schedule(ctx, c["id"])


def _busy(ctx, c) -> bool:
    pu = parse(c["paused_until"])
    if pu and pu > ctx.now:
        return True
    return bool(ctx.db.one("SELECT 1 FROM handoffs WHERE contact_id=? AND state IN ('queued','rotating','escalated','accepted')",
                           (c["id"],)))


def process(ctx, limit: int = 500, worker: str = "local") -> int:
    """Run due events for this team, one at a time, in priority order.
    The multi-worker loop for Postgres lives in roi/queue.py and calls run_event()."""
    n = 0
    while n < limit:
        ev = ctx.db.claim_event(ctx.now, worker, org=ctx.db.tenant)
        if not ev:
            break
        run_event(ctx, ev)
        n += 1
    return n


def run_event(ctx, ev: dict):
    """Handle one claimed event and record the outcome. Never raises."""
    try:
        cid = handle(ctx, ev)
        ctx.db.finish_event(ctx.now, ev["id"], "done", contact_id=cid)
    except Exception as e:
        ctx.db.finish_event(ctx.now, ev["id"], "dead_letter", error=str(e)[:500])
        ctx.say("maestro", f"Event {ev['id']} failed and went to the dead-letter queue: {e}", ev["contact_id"])


def emit(ctx, type_, contact_id=None, payload=None) -> int:
    return ctx.db.emit(ctx.now, type_, contact_id, payload, PRIORITY.get(type_, 5))
