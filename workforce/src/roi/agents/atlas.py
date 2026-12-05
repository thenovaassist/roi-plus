"""04 Atlas: clean, source-linked contact records. Never merges, never contacts anyone."""
from __future__ import annotations

from ..util import iso, new_id, parse


def upsert_contact(ctx, data: dict) -> str:
    """Create or update a contact from a lead event or FUB person. Returns contact id."""
    db, now = ctx.db, ctx.now
    existing = None
    if data.get("crm_id"):
        existing = db.one("SELECT * FROM contacts WHERE organization_id=? AND crm_id=?", (db.tenant, str(data["crm_id"])))
    if not existing and data.get("phone"):
        existing = db.one("SELECT * FROM contacts WHERE organization_id=? AND phone=?", (db.tenant, _norm_phone(data["phone"])))
    fields = {k: data.get(k) for k in ("first_name", "last_name", "email", "source", "stage", "inquiry_type", "owner")
              if data.get(k) is not None}
    if data.get("phone"):
        fields["phone"] = _norm_phone(data["phone"])
    consent = consent_from(ctx.policy, data)
    if consent is not None:
        fields["consent_sms"] = consent
    if data.get("last_human_activity_at"):
        fields["last_human_activity_at"] = data["last_human_activity_at"]
    if existing:
        fields["updated_at"] = iso(now)
        db.update_contact(existing["id"], **fields)
        ctx.say("atlas", "Updated contact record", existing["id"])
        return existing["id"]
    cid = new_id("c")
    created = data.get("created_at") or iso(now)
    db.x("INSERT INTO contacts(id,organization_id,crm_id,created_at,updated_at) VALUES(?,?,?,?,?)",
         (cid, db.tenant, str(data["crm_id"]) if data.get("crm_id") else None, created, iso(now)))
    db.update_contact(cid, **fields)
    ctx.say("atlas", f"New contact: {fields.get('first_name','?')} {fields.get('last_name','')} "
                     f"(source: {fields.get('source','unknown')})", cid)
    return cid


def consent_from(policy, data: dict):
    """Texting consent for automation. 1 or 0 when known, None to leave the record as it is.

    Explicit wins (a form checkbox, an opt-in). Otherwise consent is only granted, never assumed:
    a CRM tag in consent.consent_tags, or a lead source the broker confirmed collects consent
    (consent.consented_sources). Everything else stays at the default: no automated texts."""
    if data.get("consent_sms") is not None:
        return 1 if data["consent_sms"] else 0
    tags = {str(t).strip().lower() for t in (data.get("tags") or [])}
    if tags & {t.lower() for t in (policy.get("consent.consent_tags") or [])}:
        return 1
    src = (data.get("source") or "").strip().lower()
    if src and src in {x.lower() for x in (policy.get("consent.consented_sources") or [])}:
        return 1
    return None


def _norm_phone(p: str) -> str:
    digits = "".join(ch for ch in str(p) if ch.isdigit())
    if len(digits) == 10:
        digits = "1" + digits
    return "+" + digits if digits else p


def coverage(ctx) -> dict:
    db = ctx.db
    total = db.one("SELECT COUNT(*) n FROM contacts WHERE organization_id=?", (db.tenant,))["n"]
    def missing(col):
        return db.one(f"SELECT COUNT(*) n FROM contacts WHERE organization_id=? AND ({col} IS NULL OR {col}='')", (db.tenant,))["n"]
    return {"contacts": total, "missing_phone": missing("phone"), "missing_email": missing("email"),
            "missing_owner": missing("owner"), "missing_source": missing("source")}


def duplicate_candidates(ctx) -> list[dict]:
    """Suggestions only. A human always decides merges."""
    db = ctx.db
    return db.q("SELECT lower(email) AS email, COUNT(*) AS n, GROUP_CONCAT(id) AS ids FROM contacts "
                "WHERE organization_id=? AND email IS NOT NULL GROUP BY lower(email) HAVING COUNT(*) > 1", (db.tenant,))


def poll_fub_replies(ctx, days: int = 14) -> int:
    return poll_replies(ctx, days)


def poll_replies(ctx, days: int = 14) -> int:
    """Read client replies from the CRM's text history (read-only) for contacts ROI is talking to.
    Texts from before ROI's first message to a contact are old history and never trigger a reply;
    a reply that arrives seconds after Sofia's text is still picked up."""
    if not ctx.crm:
        return 0
    from datetime import timedelta
    since = iso(ctx.now - timedelta(days=days))
    active = ctx.db.q("SELECT c.id, c.crm_id, MIN(m.at) AS first_out FROM contacts c JOIN messages m ON m.contact_id=c.id "
                      "WHERE c.organization_id=? AND c.suppressed=0 AND c.crm_id IS NOT NULL AND m.direction='out' "
                      "GROUP BY c.id, c.crm_id HAVING MAX(m.at)>=?",
                      (ctx.db.tenant, since))
    new = 0
    for c in active:
        first_look = not ctx.db.one("SELECT 1 FROM seen WHERE organization_id=? AND provider='fub_text' AND contact_id=?",
                                    (ctx.db.tenant, c["id"]))
        try:
            texts = ctx.crm.texts(c["crm_id"], limit=25)
        except Exception as e:
            ctx.say("atlas", f"Could not read CRM texts: {e}", c["id"])
            continue
        for t in sorted(texts, key=lambda x: str(x.get("created") or "")):
            ref = str(t.get("id"))
            if ctx.db.one("SELECT 1 FROM seen WHERE organization_id=? AND provider='fub_text' AND ref=?",
                         (ctx.db.tenant, ref)):
                continue
            ctx.db.x("INSERT INTO seen(organization_id,provider,ref,contact_id,at) VALUES(?,'fub_text',?,?,?)",
                     (ctx.db.tenant, ref, c["id"], iso(ctx.now)))
            created, first_out = parse(t.get("created")), parse(c["first_out"])
            older_history = first_look and created and first_out and created < first_out
            if not t.get("incoming") or older_history:
                continue
            body = t.get("body") or ""
            ctx.db.emit(ctx.now, "message.inbound", c["id"], {"body": body, "channel": "sms"}, 1)
            new += 1
        if first_look:
            ctx.db.x("INSERT INTO seen(organization_id,provider,ref,contact_id,at) VALUES(?,'fub_text',?,?,?) "
                     "ON CONFLICT(organization_id,provider,ref) DO NOTHING",
                     (ctx.db.tenant, f"first_look:{c['id']}", c["id"], iso(ctx.now)))
    if new:
        ctx.say("atlas", f"{new} new client repl{'y' if new == 1 else 'ies'} read from the CRM")
    return new


OPEN_HANDOFF_STATES = ("queued", "rotating", "escalated", "accepted")


def roster_by_crm_user(policy) -> dict:
    """CRM user id -> roster id. Roster entries use crm_user_id (fub_user_id still read for older rosters)."""
    people = (policy.roster.get("agents") or []) + (policy.roster.get("team_leads") or [])
    out = {}
    for a in people:
        uid = a.get("crm_user_id", a.get("fub_user_id"))
        if uid is not None:
            out[str(uid)] = a["id"]
    return out


def _after(ts, start) -> bool:
    t = parse(str(ts)) if ts else None
    return bool(t and start and t >= start)


def watch_handoffs(ctx) -> int:
    """Turn what agents do in the team's CRM into Baton events, so rotation stops the moment someone takes the lead.

    For every open handoff (a handful at a time, so this is cheap):
      - the lead's assigned user changed to a roster agent since the handoff began -> agent.accept
      - a roster agent logged a call on the lead since it began                    -> human.activity (call)
      - a roster agent sent the lead a text since it began                        -> human.activity (text)
    Every FUB record is acted on once (seen table). Needs `crm_user_id` on each roster entry.
    """
    if not ctx.crm:
        return 0
    db, roster = ctx.db, roster_by_crm_user(ctx.policy)
    rows = db.q("SELECT h.id, h.state, h.started_at, h.created_at, h.first_call_at, c.id AS cid, c.crm_id "
                "FROM handoffs h JOIN contacts c ON c.id=h.contact_id "
                "WHERE h.organization_id=? AND h.state IN ('queued','rotating','escalated','accepted') "
                "AND h.first_call_at IS NULL AND c.crm_id IS NOT NULL", (db.tenant,))
    emitted = 0

    def once(ref: str, cid: str) -> bool:
        if db.one("SELECT 1 FROM seen WHERE organization_id=? AND provider='crm_watch' AND ref=?", (db.tenant, ref)):
            return False
        db.x("INSERT INTO seen(organization_id,provider,ref,contact_id,at) VALUES(?,'crm_watch',?,?,?) "
             "ON CONFLICT(organization_id,provider,ref) DO NOTHING", (db.tenant, ref, cid, iso(ctx.now)))
        return True

    for h in rows:
        start = parse(h["created_at"])
        try:
            person = ctx.crm.person(h["crm_id"])
            calls = ctx.crm.calls(h["crm_id"], limit=10)
            texts = ctx.crm.texts(h["crm_id"], limit=10)
        except Exception as e:
            ctx.say("atlas", f"Could not check the CRM for handoff {h['id']}: {e}", h["cid"])
            continue
        assigned = str(person.get("assigned_user_id") or "")
        base_ref = f"baseline:{h['id']}"
        base = db.one("SELECT contact_id FROM seen WHERE organization_id=? AND provider='crm_watch_base' AND ref=?",
                      (db.tenant, base_ref))
        if not base:  # remember who owned the lead in FUB when the handoff began
            db.x("INSERT INTO seen(organization_id,provider,ref,contact_id,at) VALUES(?,'crm_watch_base',?,?,?) "
                 "ON CONFLICT(organization_id,provider,ref) DO NOTHING", (db.tenant, base_ref, assigned, iso(ctx.now)))
        elif h["state"] in ("queued", "rotating", "escalated") and assigned and assigned != base["contact_id"] \
                and assigned in roster and once(f"assign:{h['id']}:{assigned}", h["cid"]):
            db.emit(ctx.now, "agent.accept", h["cid"], {"handoff_id": h["id"], "agent": roster[assigned], "via": "crm_claim"}, 1)
            ctx.say("atlas", f"{roster[assigned]} claimed the lead in the CRM", h["cid"])
            emitted += 1
        for call in calls:
            uid = str(call.get("user_id") or "")
            if uid in roster and _after(call.get("created"), start) and once(f"call:{call.get('id')}", h["cid"]):
                if h["state"] != "accepted" and once(f"assign:{h['id']}:{uid}", h["cid"]):
                    db.emit(ctx.now, "agent.accept", h["cid"], {"handoff_id": h["id"], "agent": roster[uid], "via": "crm_call"}, 0)
                db.emit(ctx.now, "human.activity", h["cid"], {"agent": roster[uid], "kind": "call"}, 0)
                emitted += 1
        for t in texts:
            uid = str(t.get("user_id") or "")
            if uid in roster and not t.get("incoming") and _after(t.get("created"), start) \
                    and once(f"text:{t.get('id')}", h["cid"]):
                db.emit(ctx.now, "human.activity", h["cid"], {"agent": roster[uid], "kind": "text"}, 0)
                emitted += 1
    return emitted
