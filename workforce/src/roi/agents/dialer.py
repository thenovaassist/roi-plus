"""Dialer: the call queue for a human caller, with context, a script and dispositions. People make the calls."""
from __future__ import annotations

from datetime import timedelta

from .. import work
from ..util import in_window, parse
from . import guardian


def queue(ctx, caller: str, reason: str = "your home search", callback_number: str = "") -> dict:
    p = ctx.policy
    if not in_window(ctx.now, p.get("tenant.timezone"), p.get("contact_hours.proactive_outreach")):
        return {"status": "blocked", "reason_codes": ["OUTSIDE_CALL_WINDOW"], "calls": []}
    skip = set(p.get("dialer.skip_dispositions", []))
    block = ctx.now - timedelta(hours=p.get("dialer.recall_block_hours", 24))
    recent = {r["contact_id"] for r in work.find(ctx, agent="dialer", kind="call_result") if parse(r["created_at"]) >= block}
    skipped_states = {h["contact_id"] for h in ctx.db.q(
        "SELECT contact_id, disposition FROM handoffs WHERE organization_id=? AND disposition IS NOT NULL", (ctx.db.tenant,))
        if h["disposition"] in skip}
    calls, held = [], []
    rows = ctx.db.q("SELECT * FROM contacts WHERE organization_id=? AND suppressed=0 ORDER BY last_inbound_at DESC, id",
                    (ctx.db.tenant,))
    for c in rows:
        why = None
        if not c["phone"]:
            why = "NO_PHONE"
        elif c["paused_until"] and parse(c["paused_until"]) > ctx.now:
            why = "HUMAN_TAKEOVER"       # an agent is already talking to them
        elif c["id"] in recent:
            why = "CALLED_RECENTLY"
        elif c["id"] in skipped_states:
            why = "DISPOSITION_SKIP"
        if why:
            held.append({"contact_id": c["id"], "reason": why})
            continue
        fill = {"first_name": c["first_name"] or "there", "agent_name": caller, "team_name": p.get("tenant.team_name", ""),
                "reason": reason, "callback_number": callback_number}
        calls.append({"contact_id": c["id"], "name": c["first_name"], "phone": c["phone"], "language": c["language"],
                      "opener": p.get("dialer.opener", "").format(**fill),
                      "voicemail": p.get("dialer.voicemail", "").format(**fill) if p.get("dialer.voicemail_allowed") else None,
                      "last_messages": [m["body"] for m in ctx.db.messages(c["id"], 3)]})
        if len(calls) >= p.get("dialer.max_queue", 40):
            break
    item = work.file(ctx, "dialer", "call_queue", {"caller": caller, "calls": calls, "held": held,
                     "note": "A person places every call and owns the do-not-call check."}, "assigned", owner=caller)
    ctx.say("dialer", f"Call queue for {caller}: {len(calls)} calls, {len(held)} held back")
    return {"status": "ready", "item_id": item["id"], "calls": calls, "held": held}


def record(ctx, contact_id: str, disposition: str, by: str, callback_at=None, note: str | None = None) -> dict:
    if disposition not in ctx.policy.get("dialer.dispositions", []):
        raise ValueError(f"unknown disposition {disposition}")
    if not work.is_person(by):
        raise PermissionError("A person records call outcomes.")
    if not ctx.db.contact(contact_id):   # another team's contact is invisible here
        raise KeyError(contact_id)
    if disposition == "opt_out":
        guardian.suppress(ctx, contact_id, "OPT_OUT_ON_CALL")   # stop means stop, on every channel
    if disposition == "has_agent":
        ctx.db.update_contact(contact_id, next_cadence_at=None, next_check_at=None)  # acquisition outreach pauses
    return work.file(ctx, "dialer", "call_result", {"disposition": disposition, "by": by, "note": note,
                     "callback_at": str(callback_at or "")}, "done", contact_id=contact_id, owner=by,
                     due_at=callback_at if disposition == "callback" else None)
