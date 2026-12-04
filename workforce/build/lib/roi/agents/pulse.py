"""08 Pulse: next-check dates, decay, value-first reasons. Never competes with a human."""
from __future__ import annotations

import json
from datetime import timedelta

from ..util import iso, parse


def cadence_days(ctx, timeline_days: int | None, unanswered: int) -> int | None:
    p = ctx.policy.get("pulse.cadence_days_by_timeline")
    if timeline_days is None or timeline_days > 365:
        base = p["365+"]
    elif timeline_days <= 90:
        base = p["0-90"]
    elif timeline_days <= 180:
        base = p["91-180"]
    else:
        base = p["181-365"]
    d = ctx.policy.get("pulse.decay")
    if unanswered >= d["park_after_unanswered"]:
        return None  # parked
    if unanswered >= d["double_interval_after_unanswered"]:
        base *= 2
    return base


def schedule(ctx, contact_id: str):
    c = ctx.db.contact(contact_id)
    f = ctx.db.facts(contact_id)
    tl = json.loads(f["timeline_days"]["value"]) if "timeline_days" in f else None
    days = cadence_days(ctx, tl, c["unanswered"] or 0)
    if days is None:
        park = ctx.policy.get("pulse.decay.park_days", 90)
        nxt = ctx.now + timedelta(days=park)
        ctx.say("pulse", f"Parked after {c['unanswered']} unanswered touches; one requalify touch in {park} days", contact_id)
    else:
        nxt = ctx.now + timedelta(days=days)
        ctx.say("pulse", f"Nurture: next value-first check-in in {days} days", contact_id)
    ctx.db.update_contact(contact_id, next_check_at=iso(nxt), next_cadence_at=None)


def due(ctx) -> list[dict]:
    return ctx.db.q("SELECT * FROM contacts WHERE organization_id=? AND suppressed=0 AND next_check_at IS NOT NULL AND next_check_at<=?",
                    (ctx.db.tenant, iso(ctx.now)))


def reason_for(ctx, contact) -> str | None:
    """Value-first reason. v0.1: a new Scout match. Without a real reason, no touch."""
    from . import scout
    matches = scout.matches(ctx, contact["id"])
    if matches:
        return "A home just came up that fits what you described." if contact["language"] != "es" else \
            "Salió una casa que encaja con lo que buscas."
    return None
