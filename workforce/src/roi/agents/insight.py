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
