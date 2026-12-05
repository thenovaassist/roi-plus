"""17 Insight: measures from the record only. Never counts shadow drafts as sends or sets as attendance."""
from __future__ import annotations

import statistics

from ..util import minutes_between, parse
from . import atlas


def report(ctx) -> dict:
    db, t = ctx.db, ctx.db.tenant
    temps = {r["temperature"] or "UNSCORED": r["n"] for r in
             db.q("SELECT temperature, COUNT(*) n FROM contacts WHERE organization_id=? GROUP BY temperature", (t,))}
    hs = db.q("SELECT * FROM handoffs WHERE organization_id=?", (t,))
    accept = [minutes_between(parse(h["started_at"]), parse(h["accepted_at"])) for h in hs if h["accepted_at"]]
    first_call = [minutes_between(parse(h["accepted_at"]), parse(h["first_call_at"])) for h in hs
                  if h["accepted_at"] and h["first_call_at"]]
    incidents = db.q("SELECT * FROM audit WHERE organization_id=? AND action LIKE 'INCIDENT%'", (t,))
    decisions = {r["decision"]: r["n"] for r in
                 db.q("SELECT decision, COUNT(*) n FROM proposals WHERE organization_id=? GROUP BY decision", (t,))}
    outbox = {r["status"]: r["n"] for r in db.q("SELECT status, COUNT(*) n FROM outbox WHERE organization_id=? GROUP BY status", (t,))}
    offers = {r["agent_id"]: r["n"] for r in
              db.q("SELECT agent_id, COUNT(*) n FROM offers WHERE organization_id=? AND kind IN ('rotation','owner') GROUP BY agent_id", (t,))}
    review = db.q("SELECT reason_codes, COUNT(*) n FROM proposals WHERE organization_id=? AND decision='REVIEW' GROUP BY reason_codes", (t,))
    return {
        "mode": ctx.policy.mode,
        "contacts_by_temperature": temps,
        "handoffs": len(hs),
        "handoffs_accepted": len(accept),
        "median_minutes_to_accept": round(statistics.median(accept), 1) if accept else None,
        "median_minutes_accept_to_first_call": round(statistics.median(first_call), 1) if first_call else None,
        "incidents": len(incidents),
        "guardian_decisions": decisions,
        "review_reasons": {r["reason_codes"]: r["n"] for r in review},
        "outbox": outbox,
        "note": "shadow_sent = what ROI would have sent. Nothing reached a client or agent.",
        "rotation_offers_by_agent": offers,
        "coverage": atlas.coverage(ctx),
    }


def render(rep: dict) -> str:
    lines = [f"ROI daily report  (mode: {rep['mode']})", "-" * 46]
    for k, v in rep.items():
        if k in ("mode",):
            continue
        lines.append(f"{k.replace('_', ' ')}: {v}")
    return "\n".join(lines)


def morning(ctx, hours: int = 24) -> dict:
    """The last day in one text: leads, hot handoffs, Sofia, replies, what's waiting on a human, health."""
    from datetime import timedelta
    from zoneinfo import ZoneInfo
    from ..util import iso
    db, t = ctx.db, ctx.db.tenant
    since = iso(ctx.now - timedelta(hours=hours))
    one = lambda sql, *a: (db.one(sql, (t, since, *a)) or {}).get("n") or 0
    new = one("SELECT COUNT(*) AS n FROM contacts WHERE organization_id=? AND created_at>=?")
    hot = db.q("SELECT started_at, accepted_at FROM handoffs WHERE organization_id=? AND created_at>=?", (t, since))
    acc = [minutes_between(parse(h["started_at"]), parse(h["accepted_at"])) for h in hot if h["accepted_at"]]
    incidents = one("SELECT COUNT(*) AS n FROM audit WHERE organization_id=? AND at>=? AND action LIKE 'INCIDENT%'")
    texts = one("SELECT COUNT(*) AS n FROM outbox WHERE organization_id=? AND at>=? AND capability='client_message' "
                "AND status IN ('sent','shadow_sent','queued')")
    replies = one("SELECT COUNT(*) AS n FROM messages WHERE organization_id=? AND at>=? AND direction='in'")
    review = one("SELECT COUNT(*) AS n FROM proposals WHERE organization_id=? AND created_at>=? AND status='review'")
    consent = one("SELECT COUNT(*) AS n FROM proposals WHERE organization_id=? AND created_at>=? "
                  "AND reason_codes LIKE '%NO_SMS_CONSENT%'")
    failed = one("SELECT COUNT(*) AS n FROM events WHERE organization_id=? AND created_at>=? AND status='dead_letter'")
    top = ""
    from . import census
    m = census.latest(ctx)
    if m and m["data"].get("opportunities"):
        o = m["data"]["opportunities"][0]
        top = f" Top opportunity: {o['name']} ({o['size'] if o['size'] is not None else '?'})."
    day = ctx.now.astimezone(ZoneInfo(ctx.policy.tz)).strftime("%a")
    shadow = " (shadow)" if ctx.policy.mode == "shadow" else ""
    speed = f", median {round(statistics.median(acc))} min to accept" if acc else ""
    text = (f"ROI morning report, {day}: {new} new leads, {len(hot)} hot handed off{speed}, {incidents} incidents. "
            f"Sofia {texts} texts{shadow}, {replies} replies. Waiting on you: {review} drafts to review, "
            f"{consent} need consent.{top} Health: {failed} failed jobs.")
    return {"text": text, "new": new, "hot": len(hot), "incidents": incidents, "texts": texts, "replies": replies,
            "review": review, "need_consent": consent, "failed_jobs": failed}


def tick(ctx):
    """Scheduler hook: send the morning report once a day at insight.daily_ops_report (local time)."""
    from zoneinfo import ZoneInfo
    from ..util import iso
    who = ctx.policy.get("insight.report_to") or []
    if not who:
        return None
    at = ctx.policy.get("insight.daily_ops_report", "07:00")
    local = ctx.now.astimezone(ZoneInfo(ctx.policy.tz))
    h, mnt = map(int, at.split(":"))
    if (local.hour, local.minute) < (h, mnt):
        return None
    day0 = local.replace(hour=0, minute=0, second=0, microsecond=0)
    if ctx.db.one("SELECT 1 FROM audit WHERE organization_id=? AND action='MORNING_REPORT' AND at>=?",
                  (ctx.db.tenant, iso(day0))):
        return None
    r = morning(ctx)
    for person in who:
        ctx.propose("insight", "agent_alert", None, {"to": person, "kind": "morning_report", "critical": True,
                                                     "text": r["text"]})
    ctx.db.audit(ctx.now, "insight", "MORNING_REPORT", text=r["text"])
    return r
