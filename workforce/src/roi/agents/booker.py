"""09 Booker: two real, verified slots. Never invents availability.

Booker doesn't decide on its own where calendars live. Census researches the team's CRM and writes two routes:

  check_availability: calendar_file   tenants/<tenant>/calendars.json (v0.1 test stand-in, and the default
                                      before Census has researched):
                                      {"isacc": [["2026-12-04T15:00:00Z", "2026-12-04T17:00:00Z"]], ...}
                      crm             the CRM's own calendar is the agents' calendar: slots go to the client
                      agent_confirm   the CRM sees only part of the calendar (FUB can't see synced Google events):
                                      Booker suggests two times and the agent confirms before the client hears them
                      google_calendar real free/busy (adapter not built yet: falls back to a person)
                      agent           a person schedules
  book_appointment:   crm             a proposal to Guardian; Courier creates the appointment in the CRM with the
                                      agent invited, so it lands on their synced calendar
                      agent           Baton hands the booking to a person
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, time
from zoneinfo import ZoneInfo

from ..config import tenant_dir
from ..util import UTC, iso, parse


def availability_source(ctx) -> str:
    from .census_research import latest, route
    if latest(ctx) is None:  # before Census has researched (v0.1, the simulator): the test calendar file
        return "calendar_file"
    return route(ctx, "check_availability")["via"]


def crm_user(ctx, roster_id: str):
    a = ctx.policy.agent(roster_id) or {}
    return a.get("crm_user_id") or a.get("fub_user_id")


def crm_busy(ctx, people: list[str]) -> dict:
    """Busy blocks from the CRM's own appointments for each attendee, over the booking horizon."""
    end = ctx.now + timedelta(hours=ctx.policy.get("booker.booking_horizon_hours", 72))
    out = {}
    for person in people:
        uid = crm_user(ctx, person)
        if not uid:
            continue
        rows = ctx.crm.appointments(str(uid), iso(ctx.now), iso(end))
        out[person] = [(parse(a["start"]), parse(a["end"])) for a in rows if a.get("start") and a.get("end")]
    return out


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


def find_slots(ctx, kind: str, people: list[str], cal: dict | None = None) -> list[tuple[datetime, datetime]]:
    p, now = ctx.policy, ctx.now
    tz = ZoneInfo(p.tz)
    dur = timedelta(minutes=p.get(f"booker.durations_minutes.{kind}", 60))
    buf = timedelta(minutes=p.get("booker.travel_buffer_minutes", 30))
    lead = timedelta(hours=p.get("booker.min_lead_time_hours_without_agent_confirm", 3))
    horizon = now + timedelta(hours=p.get("booker.booking_horizon_hours", 72))
    open_h, close_h = (time(*map(int, s.split(":"))) for s in p.get("booker.bookable_hours", ["09:00", "19:00"]))
    cal = busy(ctx) if cal is None else cal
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
    from . import baton, sofia
    c = ctx.db.contact(contact_id)
    people = attendees(ctx, kind, c)
    source = availability_source(ctx)
    if source in ("agent", "google_calendar") or (source in ("crm", "agent_confirm") and not ctx.crm):
        why = "the Google Calendar adapter isn't built yet" if source == "google_calendar" else "no calendar Booker can read"
        ctx.say("booker", f"Can't check calendars ({why}); routing to Baton for a human to schedule", contact_id)
        baton.start(ctx, contact_id, "APPOINTMENT_NEEDS_HUMAN_SCHEDULING", trace_id)
        return []
    cal = crm_busy(ctx, people) if source in ("crm", "agent_confirm") else None
    slots = find_slots(ctx, kind, people, cal)
    if source == "agent_confirm" and len(slots) >= 2:
        tz = ZoneInfo(ctx.policy.tz)
        fmt = lambda d: d.astimezone(tz).strftime("%A at %-I:%M %p").replace(":00 ", " ")
        times = f"{fmt(slots[0][0])} or {fmt(slots[1][0])}"
        ctx.say("booker", f"Suggested {kind} times {times}; the CRM can't see synced calendars, so the agent confirms first", contact_id)
        baton.start(ctx, contact_id, "APPOINTMENT_TIMES_NEED_AGENT_CONFIRM", trace_id)
        ctx.propose("baton", "crm_note", contact_id, {"subject": "ROI suggested appointment times",
                    "body": f"Client asked for a {kind.replace('_', ' ')}. Free in the CRM calendar: {times}. "
                            "Check your own calendar, then offer one to the client."}, trace_id)
        return slots
    if len(slots) < 2:
        ctx.say("booker", f"Fewer than 2 verified slots in the next 72 h for {people}; routing to Baton for a human to schedule", contact_id)
        baton.start(ctx, contact_id, "APPOINTMENT_NEEDS_HUMAN_SCHEDULING", trace_id)
        return []
    tz = ZoneInfo(ctx.policy.tz)
    fmt = lambda d: d.astimezone(tz).strftime("%A at %-I:%M %p").replace(":00 ", " ")
    ctx.say("booker", f"Verified {kind} slots with {', '.join(people)}: {fmt(slots[0][0])}, {fmt(slots[1][0])}", contact_id)
    sofia.send(ctx, contact_id, "slots", extra={"s1": fmt(slots[0][0]), "s2": fmt(slots[1][0])}, trace_id=trace_id)
    return slots


def book(ctx, contact_id: str, start: datetime, end: datetime, kind: str = "buyer_consult",
         agent_confirmed: bool = False, trace_id=None):
    """Put a time the client accepted on the agent's calendar, by the route Census chose for this CRM."""
    from . import baton
    from .census_research import route
    c = ctx.db.contact(contact_id)
    people = attendees(ctx, kind, c)
    how = route(ctx, "book_appointment")["via"]
    user_ids = [str(u) for u in (crm_user(ctx, x) for x in people) if u]
    if how != "crm" or not user_ids:
        why = "no agent CRM user id in the roster" if how == "crm" else f"route is {how}"
        ctx.say("booker", f"Client picked a time; a person books it ({why})", contact_id)
        baton.start(ctx, contact_id, "CLIENT_PICKED_A_TIME_AGENT_BOOKS", trace_id)
        return None
    name = f"{c['first_name'] or ''} {c['last_name'] or ''}".strip() or "client"
    payload = {"title": f"{kind.replace('_', ' ').title()}: {name}", "kind": kind,
               "start": iso(start), "end": iso(end), "user_ids": user_ids,
               "invite_client": bool(ctx.policy.get("booker.crm_invite_client")),
               "send_invitation": bool(ctx.policy.get("booker.crm_send_invitation")),
               "availability": availability_source(ctx), "agent_confirmed": agent_confirmed,
               "description": "Booked by ROI (Booker). Confirm with the client the day before."}
    res = ctx.propose("booker", "crm_appointment", contact_id, payload, trace_id)
    ctx.say("booker", f"Booking {payload['title']} in the CRM: {res['decision']} {res['reasons'] or ''}".strip(), contact_id)
    return res
