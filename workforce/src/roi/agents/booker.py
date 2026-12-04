"""09 Booker: two real, verified slots. Never invents availability.

v0.1 reads busy times from tenants/<tenant>/calendars.json (Google Calendar adapter comes next):
{"isacc": [["2026-12-04T15:00:00Z", "2026-12-04T17:00:00Z"], ...], "carla": [...]}
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, time
from zoneinfo import ZoneInfo

from ..config import tenant_dir
from ..util import UTC, iso, parse


def busy(ctx) -> dict:
    f = tenant_dir(ctx.policy.tenant) / "calendars.json"
    raw = json.loads(f.read_text()) if f.exists() else {}
    return {k: [(parse(a), parse(b)) for a, b in v] for k, v in raw.items()}


def attendees(ctx, kind: str, contact) -> list[str]:
    owner = contact["owner"]
    host = next((t["id"] for t in ctx.policy.roster.get("team_leads", []) if t.get("hosts_buyer_consults")), None)
    if kind == "buyer_consult" and host:
        return [host] + ([owner] if owner and owner != host else [])
    return [owner] if owner else ([host] if host else [])


def find_slots(ctx, kind: str, people: list[str]) -> list[tuple[datetime, datetime]]:
    p, now = ctx.policy, ctx.now
    tz = ZoneInfo(p.tz)
    dur = timedelta(minutes=p.get(f"booker.durations_minutes.{kind}", 60))
    buf = timedelta(minutes=p.get("booker.travel_buffer_minutes", 30))
    lead = timedelta(hours=p.get("booker.min_lead_time_hours_without_agent_confirm", 3))
    horizon = now + timedelta(hours=p.get("booker.booking_horizon_hours", 72))
    open_h, close_h = (time(*map(int, s.split(":"))) for s in p.get("booker.bookable_hours", ["09:00", "19:00"]))
    cal = busy(ctx)
    blocks = [iv for person in people for iv in cal.get(person, [])]
    slots = []
    cursor = (now + lead).astimezone(tz)
    cursor = cursor.replace(minute=0 if cursor.minute == 0 else 30 if cursor.minute <= 30 else 0, second=0, microsecond=0)
    if cursor < (now + lead).astimezone(tz):
        cursor += timedelta(minutes=30)
    while cursor.astimezone(UTC) + dur <= horizon and len(slots) < p.get("booker.slots_offered", 2):
        end = cursor + dur
        if cursor.time() >= open_h and end.time() <= close_h and end.date() == cursor.date():
            s, e = cursor.astimezone(UTC), end.astimezone(UTC)
            clash = any(s < b + buf and e + buf > a for a, b in blocks)
            # keep offered slots on different half-days so the client gets a real choice
            spread = all(abs((s - x[0]).total_seconds()) >= 3 * 3600 for x in slots)
            if not clash and spread:
                slots.append((s, e))
        cursor += timedelta(minutes=30)
    return slots


def offer(ctx, contact_id: str, kind: str = "buyer_consult", trace_id=None):
    from . import sofia
    c = ctx.db.contact(contact_id)
    people = attendees(ctx, kind, c)
    slots = find_slots(ctx, kind, people)
    if len(slots) < 2:
        ctx.say("booker", f"Fewer than 2 verified slots in the next 72 h for {people}; routing to Baton for a human to schedule", contact_id)
        from . import baton
        baton.start(ctx, contact_id, "APPOINTMENT_NEEDS_HUMAN_SCHEDULING", trace_id)
        return []
    tz = ZoneInfo(ctx.policy.tz)
    fmt = lambda d: d.astimezone(tz).strftime("%A at %-I:%M %p").replace(":00 ", " ")
    ctx.say("booker", f"Verified {kind} slots with {', '.join(people)}: {fmt(slots[0][0])}, {fmt(slots[1][0])}", contact_id)
    sofia.send(ctx, contact_id, "slots", extra={"s1": fmt(slots[0][0]), "s2": fmt(slots[1][0])}, trace_id=trace_id)
    return slots
