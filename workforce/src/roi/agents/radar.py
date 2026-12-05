"""12 Radar: counts and audits social traffic so no message with intent goes unanswered and every lead has a source."""
from __future__ import annotations

from collections import Counter
from datetime import timedelta

from .. import work
from ..util import minutes_between, parse


def audit(ctx, since_hours: int = 24) -> dict:
    p = ctx.policy
    since = ctx.now - timedelta(hours=since_hours)
    rows = [r for r in work.find(ctx, kind="social_lead") if parse(r["created_at"]) >= since]
    alert_m, esc_m = p.get("social.unanswered_lead_dm_alert_minutes", 15), p.get("social.unanswered_lead_dm_escalate_minutes", 30)
    by_platform, unanswered, no_source = Counter(), [], []
    for r in rows:
        pl = r["payload"]
        by_platform[pl.get("platform")] += 1
        if not pl.get("source_label"):
            no_source.append(r["id"])
        waited = minutes_between(parse(r["created_at"]), ctx.now)
        if r["status"] == "needs_review" and pl.get("intent") == "high" and waited >= alert_m:
            unanswered.append({"item_id": r["id"], "platform": pl.get("platform"), "handle": pl.get("handle"),
                               "waited_minutes": int(waited), "escalate": waited >= esc_m})
    out = {"period_hours": since_hours, "messages": len(rows), "by_platform": dict(by_platform),
           "high_intent": sum(1 for r in rows if r["payload"].get("intent") == "high"),
           "leads_created": sum(1 for r in rows if r["payload"].get("lead_event")),
           "unanswered": unanswered, "missing_source": no_source,
           "coverage_gaps": [] if rows else ["NO_SOCIAL_MESSAGES_RECORDED"]}
    ctx.db.audit(ctx.now, "radar", "SOCIAL_AUDIT", None, None, messages=len(rows), unanswered=len(unanswered))
    return out
