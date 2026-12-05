"""The compliance gate (skills/compliance-gate): a PASS/BLOCK on every outbound lead message, logged every time.

Guardian runs it. Deterministic checks first (in code, never a model): consent on file, the global suppression list
(an opt-out from any team suppresses the number for every team), quiet hours, unanswered-text cap, the sending
number's health and daily cap, and identification on a first message. Then an optional model review (Haiku, Sonnet
when unsure) for fair housing, promises, invented facts, pressure and AI honesty.

Protected: Coach may never change this module or its settings (docs/system/06-oversight-team.md).
"""
from __future__ import annotations

from datetime import timedelta

from ..util import dumps, iso, new_id, parse

PROACTIVE = {"connect", "cadence", "nurture", "reactivation", "outreach", "check_in"}

REVIEW_SYSTEM = """You review one text message a real estate assistant wants to send to a lead.
BLOCK if the draft does any of these:
- steers, references neighborhood demographics, uses "safe area" / "good schools" proxies, or treats anyone
  differently by protected class
- promises price, appreciation, financing, or legal outcomes
- states property or market facts not present in the provided data
- creates false urgency, pressure, or guilt
- denies being AI, or implies a human wrote it when the lead has sincerely asked
- is off-tone for an upset lead (that should be a handoff instead)
Otherwise PASS. Reply as JSON: {"decision":"PASS|BLOCK","reasons":["..."],"fix_hint":"one line","confidence":0.0}"""


def e164(n):
    from ..providers.twilio import e164 as f
    return f(n)


def suppressed_globally(ctx, phone) -> bool:
    p = e164(phone)
    return bool(p and ctx.db.one("SELECT 1 FROM suppression WHERE phone_e164=?", (p,)))


def suppress_number(ctx, phone, reason: str = "opt_out"):
    p = e164(phone)
    if not p:
        return
    if not ctx.db.one("SELECT 1 FROM suppression WHERE phone_e164=?", (p,)):
        ctx.db.x("INSERT INTO suppression(phone_e164,reason,created_at,source_org) VALUES(?,?,?,?)",
                 (p, reason, iso(ctx.now), ctx.db.tenant))


def consent_on_file(ctx, contact) -> bool:
    p = e164(contact["phone"])
    return bool(ctx.db.one("SELECT 1 FROM consent WHERE organization_id=? AND scope='text_ok' AND (contact_id=? OR phone_e164=?)",
                           (ctx.db.tenant, contact["id"], p or "")))


def record_consent(ctx, contact_id, phone, source: str, scope: str = "text_ok", evidence_url: str | None = None):
    ctx.db.x("INSERT INTO consent(organization_id,contact_id,phone_e164,scope,source,captured_at,evidence_url) "
             "VALUES(?,?,?,?,?,?,?)", (ctx.db.tenant, contact_id, e164(phone), scope, source, iso(ctx.now), evidence_url))


def unanswered_recent(ctx, contact) -> int:
    """Automated texts sent since the lead last wrote, within the last 7 days."""
    since = ctx.now - timedelta(days=7)
    li = parse(contact["last_inbound_at"])
    if li and li > since:
        since = li
    r = ctx.db.one("SELECT COUNT(*) AS n FROM messages WHERE organization_id=? AND contact_id=? AND direction='out' "
                   "AND at>? AND (author LIKE 'sofia%' OR author LIKE 'pulse%')", (ctx.db.tenant, contact["id"], iso(since)))
    return int(r["n"] or 0)


def sending_number(ctx, contact) -> str:
    """The number (or the agent's CRM line) a client text goes out from, for health checks and daily caps."""
    route = send_route(ctx)
    if route == "twilio_branded":
        return ctx.policy.get("courier.twilio.clients_from") or "twilio:unset"
    a = ctx.policy.agent(contact["owner"] or "") or {}
    return a.get("crm_number") or f"agent:{contact['owner'] or 'unassigned'}"


def send_route(ctx) -> str:
    r = ctx.policy.get("courier.send_route")
    if r:
        return r
    return {"twilio": "twilio_branded", "fub_ui": "fub_ui"}.get(ctx.policy.get("courier.client_message_provider"), "twilio_branded")


def number_status(ctx, number: str) -> str:
    r = ctx.db.one("SELECT status, until FROM number_health WHERE organization_id=? AND number=?", (ctx.db.tenant, number))
    if not r:
        return "ok"
    until = parse(r["until"])
    if until and until <= ctx.now:
        return "ok"
    return r["status"]


def sent_today_from(ctx, number: str) -> int:
    from zoneinfo import ZoneInfo
    start = ctx.now.astimezone(ZoneInfo(ctx.policy.tz)).replace(hour=0, minute=0, second=0, microsecond=0)
    r = ctx.db.one("SELECT COUNT(*) AS n FROM outbox WHERE organization_id=? AND capability='client_message' AND at>=? "
                   "AND status IN ('sent','shadow_sent','crm_triggered','pending') AND detail LIKE ?",
                   (ctx.db.tenant, iso(start), f'%"from": "{number}"%'))
    return int(r["n"] or 0)


def deterministic(ctx, contact, payload) -> list[str]:
    """Gate checks that Guardian's own rules don't already cover."""
    r = []
    kind = payload.get("kind", "reply")
    if contact["phone"] and suppressed_globally(ctx, contact["phone"]):
        r.append("OPTED_OUT_GLOBAL")
    if kind in PROACTIVE:
        if unanswered_recent(ctx, contact) >= int(ctx.policy.get("routing.outreach.max_unanswered_per_7d", 2)):
            r.append("UNANSWERED_CAP")
        num = sending_number(ctx, contact)
        st = number_status(ctx, num)
        if st == "paused":
            r.append("NUMBER_PAUSED")
        cap = int(ctx.policy.get("routing.outreach.per_number_daily_send_cap", 60))
        if st == "slowed":
            cap = cap // 2
        if sent_today_from(ctx, num) >= cap:
            r.append("NUMBER_DAILY_CAP")
    return r


def model_review(ctx, contact, payload) -> dict | None:
    """Haiku reviews the draft; when it's unsure, the same check runs once on Sonnet. None = no model available."""
    if not ctx.policy.get("compliance.model_review", True) or payload.get("kind") == "ai_answer":
        return None
    from ..routing import call_model
    user = dumps({"draft": payload.get("text", ""), "kind": payload.get("kind"),
                  "lead_recently_wrote": bool(contact["last_inbound_at"])})
    out = call_model(ctx, "compliance", REVIEW_SYSTEM, user, task_type="compliance_review", want_json=True,
                     max_tokens=200, lead_id=contact["id"])
    if isinstance(out, dict) and float(out.get("confidence") or 1) < float(ctx.policy.get("routing.escalation.thresholds.t3_min_confidence", 0.8)):
        again = call_model(ctx, "compliance", REVIEW_SYSTEM, user, task_type="compliance_review", want_json=True,
                           max_tokens=200, lead_id=contact["id"], triggers=["LOW_CONFIDENCE"])
        out = again if isinstance(again, dict) else out
    return out if isinstance(out, dict) else None


def log(ctx, contact_id, proposal_id, decision: str, reasons: list[str], fix_hint: str | None, draft: str | None) -> str:
    did = new_id("cd")
    ctx.db.x("INSERT INTO compliance_decisions(id,organization_id,created_at,contact_id,proposal_id,decision,reasons,fix_hint,draft) "
             "VALUES(?,?,?,?,?,?,?,?,?)", (did, ctx.db.tenant, iso(ctx.now), contact_id, proposal_id, decision,
                                            dumps(reasons), fix_hint, draft))
    return did


def passed(ctx, proposal_id: str) -> bool:
    return bool(ctx.db.one("SELECT 1 FROM compliance_decisions WHERE organization_id=? AND proposal_id=? AND decision='PASS'",
                           (ctx.db.tenant, proposal_id)))
