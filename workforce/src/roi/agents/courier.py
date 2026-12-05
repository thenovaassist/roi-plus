"""03 Courier: executes only Guardian-allowed effects; in shadow mode records what it would have done."""
from __future__ import annotations

from ..util import dumps, iso, new_id

REAL_PROVIDERS = {"crm_note", "crm_task", "crm_assign", "crm_appointment"}


def execute(ctx, proposal_id, agent, capability, contact_id, payload):
    db, p = ctx.db, ctx.policy
    live_caps = set(p.get("courier.live_capabilities", []) or [])
    oid = new_id("out")
    status, ref, detail = "shadow_sent", f"shadow:{oid}", {"why": "shadow"}
    from .compliance import passed, send_route, sending_number
    if capability == "client_message":
        detail["from"] = sending_number(ctx, db.contact(contact_id))
    route = send_route(ctx) if capability == "client_message" else None
    if p.mode != "shadow" and capability in live_caps and capability == "client_message" and route != "fub_ui":
        return _route_client_text(ctx, proposal_id, agent, contact_id, payload, route, oid, detail["from"])
    if p.mode != "shadow" and capability in live_caps:
        if capability == "agent_alert" and p.get("courier.agent_alert_provider") == "twilio":
            status, ref, detail = _twilio_agent_alert(ctx, payload)
        elif capability == "client_message" and p.get("courier.client_message_provider") == "fub_ui":
            from ..fub_ui import safe_to_send
            ok, why = safe_to_send(ctx, db.contact(contact_id))
            status, ref, detail = ("queued", f"fubui:{oid}", {"provider": "fub_ui"}) if ok else ("blocked", "", {"why": why})
        elif capability in ("agent_email", "client_email") and p.get("courier.email_provider") == "sendgrid":
            status, ref, detail = _email(ctx, payload)
        elif capability in REAL_PROVIDERS and ctx.crm:
            try:
                ref = _call_crm(ctx, capability, contact_id, payload)
                status, detail = "sent", {}
            except Exception as e:
                status, detail = "failed", {"error": str(e)[:300]}
        else:
            detail = {"why": "NO_PROVIDER_V0_1"}
    db.x("INSERT INTO outbox(id,organization_id,proposal_id,capability,contact_id,status,provider_ref,attempt,at,detail)"
         " VALUES(?,?,?,?,?,?,?,?,?,?)",
         (oid, db.tenant, proposal_id, capability, contact_id, status, ref, 1, iso(ctx.now), dumps(detail)))
    db.audit(ctx.now, "courier", status, contact_id, None, capability=capability, ref=ref)

    if capability == "client_message" and status in ("sent", "shadow_sent"):
        db.add_message(ctx.now, contact_id, "out", payload.get("channel", "sms"),
                       agent + ("[shadow]" if status == "shadow_sent" else ""), payload["text"])
        db.update_contact(contact_id, last_touch_at=iso(ctx.now))
    return {"outbox_id": oid, "status": status, "ref": ref}


def _route_client_text(ctx, proposal_id, agent, contact_id, payload, route, oid, from_):
    """Client text through the CRM send router: compliance PASS required, outbox row written before the send."""
    from .. import send_router
    from .compliance import passed
    db = ctx.db
    c = db.contact(contact_id)
    if not passed(ctx, proposal_id):
        status, ref, detail = "blocked", "", {"why": "NO_COMPLIANCE_PASS", "from": from_}
    else:
        db.x("INSERT INTO outbox(id,organization_id,proposal_id,capability,contact_id,status,provider_ref,attempt,at,detail)"
             " VALUES(?,?,?,?,?,?,?,?,?,?)", (oid, db.tenant, proposal_id, "client_message", contact_id, "pending", "", 1,
                                              iso(ctx.now), dumps({"route": route, "from": from_})))
        status, ref, detail = send_router.send(ctx, dict(c), payload, route)
        detail = {**detail, "route": route, "from": from_}
        if status == "failed":
            status = "retrying"
            send_router.schedule_retry(ctx, oid, proposal_id, contact_id)
        db.x("UPDATE outbox SET status=?, provider_ref=?, detail=? WHERE id=? AND organization_id=?",
             (status, ref, dumps(detail), oid, db.tenant))
        db.audit(ctx.now, "courier", status, contact_id, None, capability="client_message", ref=ref, route=route)
        if status == "sent":
            db.add_message(ctx.now, contact_id, "out", payload.get("channel", "sms"), agent, payload["text"])
            db.update_contact(contact_id, last_touch_at=iso(ctx.now))
        return {"outbox_id": oid, "status": status, "ref": ref}
    db.x("INSERT INTO outbox(id,organization_id,proposal_id,capability,contact_id,status,provider_ref,attempt,at,detail)"
         " VALUES(?,?,?,?,?,?,?,?,?,?)", (oid, db.tenant, proposal_id, "client_message", contact_id, status, ref, 1,
                                          iso(ctx.now), dumps(detail)))
    db.audit(ctx.now, "courier", status, contact_id, None, capability="client_message", ref=ref)
    return {"outbox_id": oid, "status": status, "ref": ref}


def _email(ctx, payload):
    """A CMA (or other report) by email, the PDF read from the database by id, never carried in the proposal."""
    from ..providers.email import EmailError, SendGrid
    att = None
    if payload.get("report_id"):
        row = ctx.db.one("SELECT pdf, pdf_name FROM cma_reports WHERE id=? AND organization_id=?",
                         (payload["report_id"], ctx.db.tenant))
        if not row or not row["pdf"]:
            return "failed", "", {"why": "REPORT_PDF_MISSING"}
        data = bytes(row["pdf"])
        if len(data) > ctx.policy.get("courier.email.max_attachment_mb", 10) * 1024 * 1024:
            return "failed", "", {"why": "ATTACHMENT_TOO_LARGE"}
        att = (row["pdf_name"] or "report.pdf", data)
    try:
        client = getattr(ctx, "email", None) or SendGrid(ctx.vault.get("SENDGRID_API_KEY", "courier") if ctx.vault else None)
        r = client.send(ctx.policy.get("courier.email.from"), payload["to"], payload["subject"], payload["text"],
                        payload.get("reply_to"), att)
        return "sent", f"email:{r.get('id') or '?'}", {"provider": "sendgrid", "to": payload["to"]}
    except (EmailError, Exception) as e:
        return "failed", "", {"error": str(e)[:300]}


def _twilio(ctx):
    if ctx.twilio is None:
        from ..providers.twilio import Twilio
        if not ctx.vault:
            raise RuntimeError("no vault for Twilio credentials")
        ctx.twilio = Twilio(ctx.vault.get("TWILIO_SID", "courier"), ctx.vault.get("TWILIO_TOKEN", "courier"))
    return ctx.twilio


def _twilio_agent_alert(ctx, payload):
    """Baton's alert to a team member. Goes to the roster phone; never to a client."""
    from ..providers.twilio import e164
    agent = ctx.policy.agent(payload.get("to", ""))
    to = e164((agent or {}).get("phone"))
    if not to:
        return "failed", "", {"why": "NO_AGENT_PHONE", "agent": payload.get("to")}
    try:
        r = _twilio(ctx).send_sms(ctx.policy.get("courier.twilio.alerts_from"), to, payload["text"])
        return "sent", f"twilio:{r['sid']}", {"provider": "twilio", "segments": r["segments"]}
    except Exception as e:
        return "failed", "", {"error": str(e)[:300]}


def _twilio_client_text(ctx, contact, payload):
    """Sofia's text to a client. Before full live mode, only numbers on the safe list can receive one."""
    from ..providers.twilio import e164
    to = e164((contact or {}).get("phone"))
    if not to:
        return "failed", "", {"why": "NO_PHONE"}
    if ctx.policy.mode != "live":
        safe = {e164(n) for n in (ctx.policy.get("courier.safe_list") or ctx.policy.get("fub_ui.safe_list") or [])}
        if to not in safe:
            return "blocked", "", {"why": "NOT_ON_SAFE_LIST_BEFORE_LIVE"}
    frm = ctx.policy.get("courier.twilio.clients_from")
    try:
        r = _twilio(ctx).send_sms(frm, to, payload["text"])
    except Exception as e:
        return "failed", "", {"error": str(e)[:300]}
    if ctx.crm and contact.get("crm_id"):
        try:  # keep the CRM the agents' single timeline; a failed log never un-sends the text
            ctx.crm.log_text(contact["crm_id"], payload["text"], to, frm)
        except Exception as e:
            ctx.say("courier", f"Text sent but not logged in the CRM: {e}", contact["id"])
    return "sent", f"twilio:{r['sid']}", {"provider": "twilio", "segments": r["segments"]}


def _call_crm(ctx, capability, contact_id, payload):
    c = ctx.db.contact(contact_id)
    if not c or not c["crm_id"]:
        raise RuntimeError("contact has no CRM id")
    user = payload.get("crm_user_id", payload.get("fub_user_id"))
    if capability == "crm_note":
        r = ctx.crm.add_note(c["crm_id"], payload.get("subject", "ROI"), payload["body"])
    elif capability == "crm_task":
        r = ctx.crm.add_task(c["crm_id"], payload["name"], payload["due"], user)
    elif capability == "crm_appointment":
        r = ctx.crm.create_appointment(c["crm_id"], payload["title"], payload["start"], payload["end"],
                                       payload["user_ids"], invite_client=bool(payload.get("invite_client")),
                                       send_invitation=bool(payload.get("send_invitation")),
                                       type_id=payload.get("type_id"), description=payload.get("description", ""),
                                       location=payload.get("location", ""))
    else:
        r = ctx.crm.assign(c["crm_id"], user)
    return f"{ctx.crm.provider}:{r or '?'}"


PRIORITY_KINDS = {"holding": 0, "reply": 1, "slots": 1, "connect": 2, "cadence": 3, "nurture": 4}


def drain(ctx, max_sends: int = 1) -> int:
    """Send queued client texts through the FUB screen-sender, one at a time, at a steady pace.
    Re-checks Guardian's hard rules first: an opt-out or human takeover after queueing cancels the send."""
    import json
    from ..fub_ui import pace_ok
    from . import guardian
    sender = getattr(ctx, "sender", None)
    if not sender:
        return 0
    rows = ctx.db.q("SELECT o.*, pr.payload, pr.agent FROM outbox o JOIN proposals pr ON pr.id=o.proposal_id "
                    "WHERE o.organization_id=? AND o.status='queued' AND o.capability='client_message' ORDER BY o.at", (ctx.db.tenant,))
    rows.sort(key=lambda r: (PRIORITY_KINDS.get(json.loads(r["payload"]).get("kind"), 5), r["at"]))
    sent = 0
    for r in rows:
        if sent >= max_sends:
            break
        ok, why = pace_ok(ctx)
        if not ok:
            break
        payload = json.loads(r["payload"])
        contact = ctx.db.contact(r["contact_id"])
        hard = guardian._hard_denies(ctx, r["agent"], "client_message", contact, payload)
        hard = [h for h in hard if not h.startswith("CAP")]  # caps were already counted when it was approved
        if hard:
            ctx.db.x("UPDATE outbox SET status='cancelled', detail=? WHERE id=?", (dumps({"why": hard}), r["id"]))
            ctx.say("courier", f"Queued text cancelled before sending ({', '.join(hard)})", r["contact_id"])
            continue
        if not contact["crm_id"]:
            ctx.db.x("UPDATE outbox SET status='failed', detail=? WHERE id=?", (dumps({"why": "NO_FUB_ID"}), r["id"]))
            continue
        try:
            res = sender.send(contact["crm_id"], payload["text"], r["id"])
            status = res["status"]
            if status == "unknown":
                status = _reconcile(ctx, contact, payload["text"])
            ctx.db.x("UPDATE outbox SET status=?, at=?, detail=? WHERE id=?",
                     (status, iso(ctx.now), dumps(res), r["id"]))
        except Exception as e:
            status = "failed"
            ctx.db.x("UPDATE outbox SET status='failed', at=?, detail=? WHERE id=?", (iso(ctx.now), dumps({"error": str(e)[:300]}), r["id"]))
        if status == "sent":
            ctx.db.add_message(ctx.now, r["contact_id"], "out", "sms", r["agent"], payload["text"])
            ctx.db.update_contact(r["contact_id"], last_touch_at=iso(ctx.now))
            ctx.say("courier", f"Sent through FUB: \"{payload['text'][:80]}\"", r["contact_id"])
        else:
            ctx.say("courier", f"Text NOT confirmed ({status}). Not retried; needs a human check.", r["contact_id"])
        sent += 1
    return sent


def _reconcile(ctx, contact, text) -> str:
    """Before any retry: ask FUB whether the text actually exists on the lead's record."""
    if not ctx.crm:
        return "unknown"
    try:
        for m in ctx.crm.texts(contact["crm_id"], limit=10):
            if (m.get("body") or "").strip()[:60] == text.strip()[:60]:
                return "sent"
    except Exception:
        return "unknown"
    return "unknown"
