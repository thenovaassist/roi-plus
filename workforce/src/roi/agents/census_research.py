"""Census, part two: the CRM researcher. Learns the team's CRM before any agent uses it, then writes each
agent's route.

Three sources, in order:
  1. what ROI already knows about this CRM (config/crm/<provider>.yaml: researched from its API docs:
     rate limits, what the API can and can't do, its traps)
  2. what this team's key may actually do (one cheap READ per capability; Census never writes)
  3. what the team connected at onboarding (policy integrations: Google Calendar, an approved MLS feed)

The result is the team's CRM profile. Its routes tell every agent how to get a job done on this CRM:

    route(ctx, "book_appointment")   -> {"via": "crm", ...}            Booker books in FUB with the agent invited
    route(ctx, "check_availability") -> {"via": "agent_confirm", ...}  FUB can't see Google events, so a person confirms
    route(ctx, "send_text")          -> {"via": "twilio", ...}         FUB's API can't send texts
    route(ctx, "listings")           -> {"via": "none", ...}           Scout stays off until an approved MLS feed

Agents never ask the CRM what it can do on their own; they read the route. A new CRM (BoldTrail, Lofty)
gets a knowledge file, an adapter, and the same routes, and no agent's code changes.

    roi census research     # probe now and print the routes
    roi census routes       # the latest profile
"""
from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import yaml

from ..config import config_dir
from ..util import dumps, iso, loads, new_id, parse

# Every job an agent may need done, and the safe answer when nothing better is known: a person does it.
NEEDS = {
    "find_people":        "Atlas and Census read people",
    "segments":           "Census reads lists, ponds and pipelines",
    "new_lead_signal":    "How Atlas hears about new leads and replies",
    "send_text":          "Sofia's texts to clients",
    "log_text":           "Keep every text on the CRM timeline",
    "agent_alert":        "Baton's alerts to agents",
    "add_note":           "Baton's brief, Nova's notes",
    "create_task":        "Baton's call-now task",
    "assign":             "Baton's rotation",
    "check_availability": "Booker finds free time",
    "book_appointment":   "Booker puts the appointment on the agent's calendar",
    "listings":           "Scout's matches and CMA comps",
}
SAFE = {n: {"via": "agent", "fallback": None, "why": "Not researched yet: a person does this"} for n in NEEDS}


def knowledge(provider: str) -> dict:
    f = Path(config_dir()) / "crm" / f"{provider}.yaml"
    if not f.exists():
        return {"provider": provider, "status": "not_researched", "capabilities": {}, "write_roles": []}
    return yaml.safe_load(f.read_text()) or {}


def probe_all(ctx, know: dict) -> dict:
    """One read per capability that has a probe. Writes are judged from the key's role, never tested."""
    caps = know.get("capabilities") or {}
    found = {}
    for name, spec in caps.items():
        spec = spec or {}
        if not spec.get("api"):
            found[name] = {"ok": False, "detail": spec.get("note") or "the CRM's API doesn't offer this"}
        elif spec.get("probe"):
            found[name] = ctx.crm.probe(spec["probe"])
        else:
            found[name] = {"ok": None, "detail": "write: judged from the key's role"}
    return found


def _role(ctx) -> str | None:
    try:
        return (ctx.crm.whoami() or {}).get("role")
    except Exception:
        return None


def build_routes(ctx, know: dict, found: dict, role: str | None) -> dict:
    p = ctx.policy
    can = lambda n: (found.get(n) or {}).get("ok") is True
    api = lambda n: bool(((know.get("capabilities") or {}).get(n) or {}).get("api"))
    writer = bool(role) and role.lower() in {r.lower() for r in (know.get("write_roles") or [])}
    write = lambda n: api(n) and writer
    r = {}

    def put(need, via, why, fallback=None):
        r[need] = {"via": via, "fallback": fallback, "why": why}

    put("find_people", "crm" if can("read_people") else "agent",
        "The key can read people" if can("read_people") else "The key can't read people; fix the key first")
    seg = [n for n in ("read_lists", "read_ponds", "read_pipelines") if can(n)]
    put("segments", "crm" if seg else "agent", f"Readable: {', '.join(seg) or 'none'}")
    put("new_lead_signal", "crm_webhooks" if can("webhooks") else "crm_polling",
        "Webhooks are available" if can("webhooks") else
        "No webhook access (register ROI as a CRM system to get it); Atlas polls instead, which uses rate limit")
    from .compliance import send_route
    sr = send_route(ctx)
    why = {"lofty_native": "Lofty sends from the agent's Lofty number and keeps the history",
           "fub_automation": "FUB automation sends from the agent's FUB number (team confirmed: "
                             f"{p.get('courier.fub_automation.confirmed_by') or 'NOT YET'})",
           "twilio_branded": ("The CRM's API can't send texts; the team's registered Twilio number sends and the text is "
                              "logged to the CRM") if api("log_text") and not api("send_text") else "Twilio sends",
           "boldtrail_campaign": "Not built: BoldTrail's trigger path isn't confirmed",
           "fub_ui": "Legacy screen-sender"}.get(sr, sr)
    put("send_text", sr, why)
    put("log_text", "crm" if write("log_text") else "agent",
        "Logged on the CRM timeline" if write("log_text") else "The key can't log texts; the agent sees them in ROI")
    put("agent_alert", "twilio" if p.get("courier.agent_alert_provider") == "twilio" else "crm_task",
        "Text to the agent's cell" if p.get("courier.agent_alert_provider") == "twilio" else "A CRM task stands in")
    for need, cap in (("add_note", "add_note"), ("create_task", "create_task"), ("assign", "assign")):
        put(need, "crm" if write(cap) else "agent",
            f"The key's role ({role}) can write this" if write(cap) else f"Role {role or 'unknown'} can't write this for the team")

    gcal = p.get("integrations.google_calendar") == "connected"
    cal_file = bool(p.get("integrations.calendar_file"))
    appt = (know.get("capabilities") or {}).get("read_appointments") or {}
    if gcal:
        put("check_availability", "google_calendar", "Real free/busy from the agents' Google calendars")
    elif cal_file:
        put("check_availability", "calendar_file", "Test calendar file (v0.1 stand-in)")
    elif can("read_appointments") and appt.get("partial"):
        put("check_availability", "agent_confirm",
            "The CRM sees only its own appointments, not synced Google or Outlook events: Booker suggests times "
            "and the agent confirms them before the client hears them", fallback="crm_appointments")
    elif can("read_appointments"):
        put("check_availability", "crm", "The CRM calendar is the agents' calendar")
    else:
        put("check_availability", "agent", "No calendar access: the agent schedules")

    if write("book_appointment"):
        put("book_appointment", "crm",
            "Booked in the CRM with the agent invited, so it lands on their synced calendar"
            + ("; the client is not invited, so the CRM sends no reminder texts" if not p.get("booker.crm_invite_client") else ""))
    elif gcal:
        put("book_appointment", "google_calendar", "Booked straight on Google Calendar")
    else:
        put("book_appointment", "agent", "The key can't create appointments: the agent books")

    mls = p.get("integrations.mls") or {}
    has_token = bool(ctx.vault and mls.get("vault_key") in (ctx.vault.names() or []))
    if mls.get("status") == "approved" and has_token and mls.get("base_url"):
        probe = mls_probe(ctx)
        if probe.get("ok"):
            put("listings", "mls_feed", f"Approved {mls.get('feed_type') or 'MLS'} feed via {mls.get('provider')}, "
                f"for: {', '.join(mls.get('approved_uses') or []) or 'uses not listed'}")
        else:
            put("listings", "none", f"Feed approved but a test read failed: {probe.get('detail')}")
    elif mls.get("status") == "approved":
        missing = [x for x, ok in (("a token in the Vault under " + str(mls.get("vault_key")), has_token),
                                   ("base_url", bool(mls.get("base_url")))) if not ok]
        put("listings", "none", "Feed approved but missing " + " and ".join(missing))
    else:
        put("listings", "none", f"No approved MLS feed (status: {mls.get('status', 'not_requested')}); Scout stays off")
    return r


def mls_probe(ctx) -> dict:
    """One read of the licensed MLS feed (never a write, never a member login)."""
    from ..mls import connect
    client = getattr(ctx, "mls", None) or connect(ctx.policy, ctx.vault, "census")
    return client.probe() if client else {"ok": False, "detail": "feed not configured"}


def research(ctx) -> dict:
    """Probe the team's CRM and write its profile. Reads only."""
    provider = getattr(ctx.crm, "provider", None) or ctx.policy.get("crm.provider") or "fub"
    know = knowledge(provider)
    found = probe_all(ctx, know) if ctx.crm else {}
    role = _role(ctx) if ctx.crm else None
    routes = build_routes(ctx, know, found, role)
    g = gaps(know, found, role, routes)
    if not ctx.crm:  # no CRM key yet: every CRM job goes to a person; listings and texting still get their routes
        for need in ("find_people", "segments", "log_text", "add_note", "create_task", "assign", "book_appointment"):
            routes[need] = dict(SAFE[need], why="No CRM key in the Vault yet")
        routes["new_lead_signal"] = {"via": "agent", "fallback": None, "why": "No CRM key in the Vault yet"}
        g.insert(0, "No CRM key in the Vault yet")
    prof = {"generated_at": iso(ctx.now), "crm": provider, "researched": know.get("status"), "role": role,
            "rate_limits": know.get("rate_limits") or {}, "capabilities": found,
            "notes": {k: (v or {}).get("note") for k, v in (know.get("capabilities") or {}).items() if (v or {}).get("note")},
            "routes": routes, "gaps": g}
    prof["summary"] = summarize(prof)
    pid = new_id("crmp")
    ctx.db.x("INSERT INTO crm_profile(id,organization_id,generated_at,crm,data,summary) VALUES(?,?,?,?,?,?)",
             (pid, ctx.db.tenant, prof["generated_at"], provider, dumps(prof), prof["summary"]))
    ctx.db.audit(ctx.now, "census", "CRM_PROFILE", profile_id=pid, crm=provider,
                 routes={k: v["via"] for k, v in prof["routes"].items()})
    ctx.say("census", prof["summary"])
    return {"id": pid, **prof}


def gaps(know, found, role, routes) -> list[str]:
    g = []
    if know.get("status") != "researched":
        g.append(f"{know.get('name', know.get('provider'))} isn't researched yet; every job goes to a person")
    if role and role.lower() not in {r.lower() for r in (know.get("write_roles") or [])}:
        g.append(f"The CRM key belongs to a {role}, not an admin: notes, tasks, assignments and bookings go to people")
    failed = [k for k, v in found.items() if v.get("ok") is False and ((know.get("capabilities") or {}).get(k) or {}).get("api")]
    if failed:
        g.append("The key couldn't read: " + ", ".join(failed))
    if routes["new_lead_signal"]["via"] == "crm_polling":
        g.append("No webhooks: Atlas polls for new leads and replies, which spends rate limit")
    if routes["check_availability"]["via"] == "agent_confirm":
        g.append("Connect Google Calendar so Booker can offer times without the agent confirming each one")
    if routes["listings"]["via"] == "none":
        g.append("No approved MLS feed: Scout is off")
    return g


def latest(ctx) -> dict | None:
    r = ctx.db.one("SELECT * FROM crm_profile WHERE organization_id=? ORDER BY generated_at DESC, id DESC LIMIT 1",
                   (ctx.db.tenant,))
    return ({"id": r["id"], "generated_at": r["generated_at"], **(loads(r["data"]) or {})} if r else None)


def route(ctx, need: str) -> dict:
    """How this team's agents get `need` done. Safe default (a person does it) until Census has researched."""
    prof = latest(ctx)
    return ((prof or {}).get("routes") or {}).get(need) or SAFE.get(need, {"via": "agent", "fallback": None, "why": "unknown need"})


def due(ctx) -> bool:
    prof = latest(ctx)
    provider = getattr(ctx.crm, "provider", None) or ctx.policy.get("crm.provider") or "fub"
    if not prof or prof.get("crm") != provider or (ctx.crm and not prof.get("capabilities")):
        return True
    days = int(ctx.policy.get("census.research_refresh_days", 7))
    return parse(prof["generated_at"]) < ctx.now - timedelta(days=days)


def summarize(prof: dict) -> str:
    r = prof["routes"]
    return (f"CRM profile for {prof['crm']} (key role: {prof.get('role') or 'unknown'}). "
            f"Booking: {r['book_appointment']['via']}; availability: {r['check_availability']['via']}; "
            f"texts: {r['send_text']['via']}; new leads: {r['new_lead_signal']['via']}; listings: {r['listings']['via']}. "
            f"{len(prof.get('gaps') or [])} gap(s).")


def render(prof: dict) -> str:
    lines = [prof["summary"], "", "Routes:"]
    for need, v in prof["routes"].items():
        lines.append(f"  {need:<19} {v['via']:<16} {v['why']}")
    if prof.get("gaps"):
        lines += ["", "Gaps:"] + [f"  - {g}" for g in prof["gaps"]]
    return "\n".join(lines)
