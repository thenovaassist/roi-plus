"""Anchor: a deal's verified timeline, and the offer log. A licensed person verifies dates before any reminder exists."""
from __future__ import annotations

from datetime import date, timedelta

from .. import work
from ..util import minutes_between, parse


def _current(ctx, deal_id: str):
    live = [t for t in work.find(ctx, agent="anchor", kind="timeline", subject=deal_id) if t["status"] in ("unverified", "confirmed")]
    return live[-1] if live else None


def build(ctx, deal_id: str, dates: dict, version: str, owner: str | None = None) -> dict:
    """dates: {milestone: {"date": "YYYY-MM-DD", "evidence": "p.3 para 5A"}}. Unknown milestones and missing evidence are flagged."""
    known, reasons, rows = ctx.policy.get("anchor.milestones", []), [], {}
    for m, v in (dates or {}).items():
        if m not in known:
            reasons.append(f"UNKNOWN_MILESTONE:{m}")
            continue
        try:
            d = date.fromisoformat(str((v or {}).get("date")))
        except ValueError:
            reasons.append(f"BAD_DATE:{m}")
            continue
        if not (v or {}).get("evidence"):
            reasons.append(f"NO_EVIDENCE:{m}")
        rows[m] = {"date": d.isoformat(), "evidence": (v or {}).get("evidence"), "status": "pending"}
    if not rows:
        return work.file(ctx, "anchor", "timeline", {"deal_id": deal_id, "version": version, "milestones": {}},
                         "blocked", reasons or ["NO_DATES"], subject=deal_id)
    old = _current(ctx, deal_id)
    if old:   # an amendment: the old timeline and its reminders are superseded, never left running
        work.set_status(ctx, old["id"], "superseded", "anchor", superseded_by_version=version)
    return work.file(ctx, "anchor", "timeline", {"deal_id": deal_id, "version": version, "milestones": rows,
                     "supersedes": old["id"] if old else None}, "unverified", reasons, subject=deal_id, owner=owner)


def verify(ctx, item_id: str, by: str) -> dict:
    it = work.get(ctx, item_id)
    if not it or it["kind"] != "timeline":
        raise KeyError(item_id)
    if not work.is_person(by):
        raise PermissionError("A licensed agent or coordinator verifies the dates.")
    if it["status"] != "unverified":
        raise PermissionError(f"This timeline is {it['status']}.")
    if any(r.startswith(("NO_EVIDENCE", "BAD_DATE")) for r in it["reason_codes"]):
        raise PermissionError("Every date needs page and paragraph evidence before it can be verified.")
    return work.set_status(ctx, item_id, "confirmed", by, verified_by=by)


def reminders(ctx, deal_id: str) -> list[dict]:
    """Reminders exist only for a verified timeline. An unverified or superseded one produces none."""
    t = _current(ctx, deal_id)
    if not t or t["status"] != "confirmed":
        return []
    out, today = [], ctx.now.date()
    for m, v in t["payload"]["milestones"].items():
        d = date.fromisoformat(v["date"])
        for n in ctx.policy.get("anchor.reminder_days_before", []):
            if d - timedelta(days=n) == today:
                out.append({"deal_id": deal_id, "milestone": m, "date": v["date"], "days_before": n, "owner": t["owner"],
                            "evidence": v["evidence"]})
    return out


def payment_change(ctx, deal_id: str, note: str) -> dict:
    """A change to wiring or payment instructions is never relayed. A person verifies it independently."""
    return work.file(ctx, "anchor", "payment_change", {"deal_id": deal_id, "note": note}, "held",
                     ["INDEPENDENT_VERIFICATION_REQUIRED"], subject=deal_id)


def log_offer(ctx, deal_id: str, version: str, agent: str, deadline=None) -> dict:
    return work.file(ctx, "anchor", "offer", {"deal_id": deal_id, "version": version, "received_at": str(ctx.now),
                     "deadline": str(deadline or ""), "presentation": "not_presented"}, "pending", subject=deal_id,
                     owner=agent, due_at=deadline, dedupe=f"offer:{deal_id}:{version}")


def offer_presented(ctx, item_id: str, by: str, waiver: str | None = None) -> dict:
    if not work.is_person(by):
        raise PermissionError("The licensed agent records the presentation.")
    return work.set_status(ctx, item_id, "confirmed", by, presentation="waiver_on_file" if waiver else "presented",
                           presented_by=by, presented_at=str(ctx.now), waiver=waiver)


def offers_to_escalate(ctx) -> list[dict]:
    limit = ctx.policy.get("anchor.offer_ack_minutes", 60)
    return [o for o in work.find(ctx, agent="anchor", kind="offer", status="pending")
            if minutes_between(parse(o["created_at"]), ctx.now) >= limit]
