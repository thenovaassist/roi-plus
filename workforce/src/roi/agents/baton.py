"""10 Baton: human handoff and agent rotation.

Timeline (minutes after start, with a protected owner):
  0-3   protected owner only
  3-9   3 lead-on agents, 2 min each, fair-share order (fewest offers in 7 days first;
        Spanish speakers first for Spanish contacts)
  9-12  first-to-claim broadcast to all lead-on agents
  12    escalate to escalation contacts
  15    incident
  30    critical page
No protected owner: every step starts 3 minutes earlier.
"""
from __future__ import annotations

from datetime import timedelta

from ..util import dumps, in_window, iso, loads, minutes_between, new_id, next_window_start, parse


def _sched(ctx, protected: bool) -> dict:
    p = ctx.policy
    own = p.get("baton.protected_owner.exclusive_window_minutes", 3) if protected else 0
    per = p.get("baton.sequential_rotation.minutes_per_agent", 2)
    n = p.get("baton.sequential_rotation.max_agents", 3)
    shift = 0 if protected else p.get("baton.no_protected_owner_shift_minutes", -3)
    bc_start = own + per * n
    return {
        "owner_end": own, "per": per, "n": n,
        "broadcast_start": bc_start,
        "broadcast_end": bc_start + p.get("baton.first_to_claim_broadcast.minutes", 3),
        "escalate": p.get("baton.escalate_team_lead_at_minute", 12) + shift,
        "incident": p.get("baton.incident_if_no_owner_at_minute", 15) + shift,
        "critical": p.get("baton.critical_page_at_minute", 30) + shift,
    }


def _protected_owner(ctx, c) -> str | None:
    if not c["owner"] or not ctx.policy.agent(c["owner"]):
        return None
    a = ctx.policy.agent(c["owner"])
    if a.get("unavailable"):
        return None
    lh = parse(c["last_human_activity_at"])
    if lh and minutes_between(lh, ctx.now) <= 30 * 1440:
        return c["owner"]
    return None


def _rotation_order(ctx, c, exclude: set) -> list[str]:
    since = iso(ctx.now - timedelta(days=7))
    agents = [a for a in ctx.policy.agents(lead_on_only=True) if a["id"] not in exclude]
    def key(a):
        offers = ctx.db.one("SELECT COUNT(*) n, MAX(at) last FROM offers WHERE organization_id=? AND agent_id=? AND at>=?",
                            (ctx.db.tenant, a["id"], since))
        lang_first = 0 if (c["language"] in (a.get("languages") or ["en"])) else 1
        return (lang_first, offers["n"], offers["last"] or "", a["id"])
    return [a["id"] for a in sorted(agents, key=key)]


def start(ctx, contact_id: str, reason: str, trace_id=None) -> str:
    db, now, p = ctx.db, ctx.now, ctx.policy
    open_h = db.one("SELECT id FROM handoffs WHERE contact_id=? AND state IN ('queued','rotating','accepted','escalated')",
                    (contact_id,))
    if open_h:
        ctx.say("baton", "Handoff already open for this contact; adding context, not starting a second one", contact_id)
        return open_h["id"]
    c = db.contact(contact_id)
    hid = new_id("ho")
    prot = _protected_owner(ctx, c)
    win = p.get("contact_hours.agent_alerts")
    start_at = now if in_window(now, p.tz, win) else next_window_start(now, p.tz, win)
    state = "rotating" if start_at == now else "queued"
    db.x("INSERT INTO handoffs(id,organization_id,contact_id,trace_id,reason,protected_owner,state,created_at,started_at,step,offered,excluded,rotation_log)"
         " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
         (hid, db.tenant, contact_id, trace_id, reason, prot, state, iso(now), iso(start_at), "new", "[]", "[]", "[]"))
    # pause automation while a human owns this
    db.update_contact(contact_id, paused_until=None)
    brief = write_brief(ctx, contact_id, reason)
    ctx.propose("baton", "crm_note", contact_id, {"subject": p.get("baton.brief_note_tag", "ROI HANDOFF BRIEF"), "body": brief}, trace_id)
    ctx.propose("baton", "crm_task", contact_id, {"name": f"HOT: call within 5 min ({reason})", "due": iso(start_at)}, trace_id)
    ctx.say("baton", f"Handoff {hid} opened ({reason}). " + (f"Protected owner: {prot}. " if prot else "No protected owner. ")
            + ("Rotation starting now." if state == "rotating" else f"Outside agent hours; rotation queued to {start_at.astimezone().strftime('%a %H:%M')}."),
            contact_id)
    # one holding message to the client, if consent and hours allow
    from . import sofia
    sofia.send(ctx, contact_id, "holding" if state == "rotating" else "holding_after_hours", extra={"handoff_id": hid}, trace_id=trace_id)
    tick_one(ctx, hid)
    return hid


def write_brief(ctx, contact_id, reason) -> str:
    import json
    c = ctx.db.contact(contact_id)
    f = ctx.db.facts(contact_id)
    known = "; ".join(f"{k}={json.loads(v['value'])} ({v['label']})" for k, v in f.items()) or "nothing verified yet"
    last = ctx.db.messages(contact_id, 3)
    lines = [f"ROI HANDOFF BRIEF | {c['temperature']} | {reason}",
             f"Who: {c['first_name']} {c['last_name'] or ''} | Language: {c['language']} | Source: {c['source']}",
             f"Known: {known}",
             "Unknown: pre-approval status is never assumed; confirm with the client",
             "Last messages: " + " | ".join(f"{m['direction']}: {m['body'][:120]}" for m in last),
             "Do next: call within 5 minutes and log the call in FUB."]
    return "\n".join(lines)


def _log(ctx, h, entry: dict):
    log = loads(h["rotation_log"]) or []
    log.append({"at": iso(ctx.now), **entry})
    ctx.db.x("UPDATE handoffs SET rotation_log=? WHERE id=?", (dumps(log), h["id"]))


ALERT_LABEL = {"owner": "Your lead", "rotation": "HOT lead offered to you", "broadcast": "HOT lead, first to claim",
               "escalation": "ESCALATION: no owner yet", "critical_page": "CRITICAL: HOT lead still unowned"}


def alert_text(ctx, h, kind: str) -> str:
    """Short, single-segment where possible: who, why, where to claim. Only the lead's first name leaves ROI."""
    c = ctx.db.contact(h["contact_id"]) or {}
    first = (c.get("first_name") or "a lead").split()[0]
    lang = " (Spanish)" if c.get("language") == "es" else ""
    link = ""
    if c.get("crm_id"):
        if ctx.crm and ctx.crm.person_link(c["crm_id"]):
            link = " " + ctx.crm.person_link(c["crm_id"])
        elif (ctx.policy.get("crm.provider") or "fub") == "fub":
            tmpl = ctx.policy.get("fub_ui.person_url", "{base_url}/2/people/view/{person_id}")
            link = " " + tmpl.format(base_url=ctx.policy.get("fub_ui.base_url", "https://app.followupboss.com"),
                                     person_id=c["crm_id"])
    crm = {"fub": "FUB", "boldtrail": "BoldTrail", "lofty": "Lofty"}.get(ctx.policy.get("crm.provider") or "fub", "the CRM")
    return f"ROI {ALERT_LABEL.get(kind, kind)}: {first}{lang}, {h['reason']}. Claim it in {crm} and call now.{link}"


def _offer(ctx, h, agent_ids: list[str], kind: str, critical=False):
    for a in agent_ids:
        ctx.db.x("INSERT INTO offers(organization_id,agent_id,handoff_id,at,kind) VALUES(?,?,?,?,?)",
                 (ctx.db.tenant, a, h["id"], iso(ctx.now), kind))
        ctx.propose("baton", "agent_alert", h["contact_id"],
                    {"to": a, "kind": kind, "critical": critical, "text": alert_text(ctx, h, kind)}, h["trace_id"])
    ctx.db.x("UPDATE handoffs SET offered=? WHERE id=?", (dumps(agent_ids), h["id"]))
    _log(ctx, h, {"step": kind, "offered": agent_ids})


def tick_one(ctx, hid: str):
    db, now = ctx.db, ctx.now
    h = db.one("SELECT * FROM handoffs WHERE id=?", (hid,))
    if not h or h["state"] in ("closed",):
        return
    if h["state"] == "queued":
        if now >= parse(h["started_at"]):
            db.x("UPDATE handoffs SET state='rotating' WHERE id=?", (hid,))
            h["state"] = "rotating"
            ctx.say("baton", "Agent hours open; rotation starting", h["contact_id"])
        else:
            return
    if h["state"] == "accepted":
        _after_accept(ctx, h)
        return
    t = minutes_between(parse(h["started_at"]), now)
    if t < 0:  # start time in the future (clock skew between servers): nothing is due yet
        return
    s = _sched(ctx, bool(h["protected_owner"]))
    excluded = set(loads(h["excluded"]) or [])
    step = h["step"]

    if h["protected_owner"] and t < s["owner_end"]:
        if step != "owner":
            db.x("UPDATE handoffs SET step='owner' WHERE id=?", (hid,))
            _offer(ctx, h, [h["protected_owner"]], "owner")
            ctx.say("baton", f"Offered to protected owner {h['protected_owner']} ({s['owner_end']} min exclusive)", h["contact_id"])
        return
    if t < s["broadcast_start"]:
        idx = int((t - s["owner_end"]) // s["per"])
        name = f"seq{idx}"
        if step != name:
            order = loads(h["plan"]) if h.get("plan") else None
            if not order:  # fix the order once per rotation so nobody is offered twice
                order = _rotation_order(ctx, db.contact(h["contact_id"]), excluded | {h["protected_owner"]})
                db.x("UPDATE handoffs SET plan=? WHERE id=?", (dumps(order), hid))
            if 0 <= idx < len(order):
                agent = order[idx]
                db.x("UPDATE handoffs SET step=? WHERE id=?", (name, hid))
                _offer(ctx, h, [agent], "rotation")
                ctx.say("baton", f"Rotation offer {idx + 1}/{s['n']} to {agent} ({s['per']} min)", h["contact_id"])
        return
    if t < s["broadcast_end"] and step not in ("broadcast", "escalated", "incident", "critical"):
        pool = [a["id"] for a in ctx.policy.agents(lead_on_only=True) if a["id"] not in excluded]
        db.x("UPDATE handoffs SET step='broadcast' WHERE id=?", (hid,))
        _offer(ctx, h, pool, "broadcast")
        ctx.say("baton", f"First-to-claim broadcast to {len(pool)} lead-on agents", h["contact_id"])
        return
    if t >= s["escalate"] and step not in ("escalated", "incident", "critical"):
        db.x("UPDATE handoffs SET step='escalated', state='escalated' WHERE id=?", (hid,))
        _offer(ctx, h, ctx.policy.escalation_contacts(), "escalation", critical=True)
        ctx.say("baton", f"No owner at minute {int(t)}. Escalated to {', '.join(ctx.policy.escalation_contacts())}", h["contact_id"])
        return
    if t >= s["incident"] and step == "escalated":
        db.x("UPDATE handoffs SET step='incident' WHERE id=?", (hid,))
        db.audit(now, "baton", "INCIDENT_NO_OWNER_15", h["contact_id"], h["trace_id"], handoff=hid)
        ctx.say("baton", "INCIDENT: no owner within the client-care SLA. Logged for Insight.", h["contact_id"])
        return
    if t >= s["critical"] and step == "incident":
        db.x("UPDATE handoffs SET step='critical' WHERE id=?", (hid,))
        _offer(ctx, h, ctx.policy.escalation_contacts(), "critical_page", critical=True)
        ctx.say("baton", "CRITICAL PAGE sent to escalation contacts", h["contact_id"])


def accept(ctx, hid: str, agent_id: str) -> bool:
    db = ctx.db
    h = db.one("SELECT * FROM handoffs WHERE id=?", (hid,))
    if not h or h["state"] not in ("rotating", "escalated"):
        ctx.say("baton", f"{agent_id} tried to accept {hid} but it is {h['state'] if h else 'missing'}", h and h["contact_id"])
        return False
    offered = set(loads(h["offered"]) or []) | set(ctx.policy.escalation_contacts())
    if agent_id not in offered:
        ctx.say("baton", f"{agent_id} tried to accept but was not offered this lead at this step", h["contact_id"])
        return False
    db.x("UPDATE handoffs SET state='accepted', owner=?, accepted_at=? WHERE id=?", (agent_id, iso(ctx.now), hid))
    db.update_contact(h["contact_id"], owner=agent_id)
    pause = ctx.policy.get("baton.human_takeover_pause_hours", 72)
    db.update_contact(h["contact_id"], paused_until=iso(ctx.now + timedelta(hours=pause)))
    a = ctx.policy.agent(agent_id) or {}
    ctx.propose("baton", "crm_assign", h["contact_id"], {"agent": agent_id, "crm_user_id": a.get("crm_user_id", a.get("fub_user_id"))}, h["trace_id"])
    _log(ctx, h, {"accepted_by": agent_id})
    ctx.say("baton", f"Accepted by {agent_id} at minute {int(minutes_between(parse(h['started_at']), ctx.now))}. "
                     "Sofia and Pulse paused. First call due within 5 min.", h["contact_id"])
    return True


def first_call(ctx, contact_id: str):
    h = ctx.db.one("SELECT * FROM handoffs WHERE contact_id=? AND state='accepted'", (contact_id,))
    if h and not h["first_call_at"]:
        ctx.db.x("UPDATE handoffs SET first_call_at=? WHERE id=?", (iso(ctx.now), h["id"]))
        ctx.say("baton", f"First call logged by {h['owner']} "
                         f"({int(minutes_between(parse(h['accepted_at']), ctx.now))} min after accept)", contact_id)


def _after_accept(ctx, h):
    if h["first_call_at"]:
        return
    reopen = ctx.policy.get("baton.after_accept.reopen_rotation_if_no_attempt_minutes", 10)
    if minutes_between(parse(h["accepted_at"]), ctx.now) >= reopen:
        excluded = set(loads(h["excluded"]) or []) | {h["owner"]}
        ctx.db.x("UPDATE handoffs SET state='rotating', owner=NULL, accepted_at=NULL, step='reopened', started_at=?, "
                 "excluded=?, protected_owner=NULL, plan=NULL WHERE id=?", (iso(ctx.now), dumps(sorted(excluded)), h["id"]))
        ctx.db.update_contact(h["contact_id"], paused_until=None)
        ctx.say("baton", f"{h['owner']} accepted but logged no call in {reopen} min. Rotation reopened "
                         f"(they were notified; nothing silent).", h["contact_id"])
        ctx.propose("baton", "agent_alert", h["contact_id"],
                    {"to": h["owner"], "kind": "reopened", "text": "Lead returned to rotation: no call logged in 10 min."},
                    h["trace_id"])
        tick_one(ctx, h["id"])


def set_disposition(ctx, contact_id: str, disposition: str):
    allowed = ctx.policy.get("dispositions", [])
    if disposition not in allowed:
        raise ValueError(f"disposition must be one of {allowed}")
    ctx.db.x("UPDATE handoffs SET disposition=?, state='closed' WHERE contact_id=? AND state='accepted'",
             (disposition, contact_id))
    ctx.say("baton", f"Disposition recorded: {disposition}", contact_id)


def tick(ctx):
    for h in ctx.db.q("SELECT id, contact_id FROM handoffs WHERE organization_id=? AND state IN ('queued','rotating','escalated','accepted')",
                      (ctx.db.tenant,)):
        with ctx.db.contact_lock(h["contact_id"]) as ok:
            if ok:
                tick_one(ctx, h["id"])
