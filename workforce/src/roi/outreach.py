"""Sofia outreach: work a CRM list (a FUB smart list, a BoldTrail or Lofty saved search) on autopilot,
then report what happened. This is the old isaiah-agent prospecting loop, rebuilt on the Workforce:
same playbook (lists, daily budgets, time windows, skip rules), but every text goes through Guardian and
Courier, and every run ends with a summary.

    roi outreach lists                         # list ids to put in the policy
    roi outreach run --campaign Sellers        # one pass now (respects the daily budget)
    roi outreach report                        # today's summary: texted, replies, hot handoffs, drafts
    outreach.auto: true                        # the scheduler runs due campaigns inside their windows

Per person in the list:
  skip   team members, DNC tags, no textable number (bad/DNC in the CRM), opted out, an agent is working
         the lead, or Sofia texted them within cooldown_days
  draft  no recorded texting consent: Sofia writes the text, Guardian holds it, the report lists it for
         an agent to send by hand
  text   everyone else: Sofia's approved first text, through Guardian (hours, caps) and Courier
"""
from __future__ import annotations

from datetime import timedelta
from zoneinfo import ZoneInfo

from .agents import atlas, sofia
from .crm.base import textable_phone, to_contact
from .util import dumps, in_window, iso, loads, new_id, parse

SENT = ("sent", "shadow_sent", "queued")


def campaigns(ctx) -> list[dict]:
    """Campaigns Sofia may work: the team's own (policy) plus the ones Census recommended and a person approved."""
    from .agents import census
    own = [c for c in (ctx.policy.get("outreach.campaigns") or [])
           if c.get("name") and (c.get("crm_list_id") or c.get("crm_list_name"))]
    names = {c["name"].lower() for c in own}
    out = own + [c for c in census.approved_campaigns(ctx) if c["name"].lower() not in names]
    if ctx.policy.get("outreach.use_day_plan", True):   # the Orchestrator's plan, top-down from the Outreach List
        from .agents import orchestrator
        plan = orchestrator.today(ctx)
        if plan and plan.get("assignments"):
            out.insert(0, {"name": DAY_PLAN, "source": "day_plan", "kind": "auto",
                           "window": ctx.policy.get("census.default_window"),
                           "daily_budget": len(plan["assignments"])})
    return out


DAY_PLAN = "Day plan"
SEGMENT_KIND = {"seller": "seller", "buyer": "buyer", "renter": "buyer"}


def _page(ctx, camp, list_id, page, offset):
    """The next people to work: from the CRM list, or from today's plan assignments in plan order."""
    if camp.get("source") != "day_plan":
        return ctx.crm.list_people(list_id, limit=page, offset=offset)
    from .agents import orchestrator
    plan = orchestrator.today(ctx) or {}
    out = []
    for a in (plan.get("assignments") or [])[offset:offset + page]:
        try:
            person = dict(ctx.crm.person(a["lead_id"]))
        except Exception:
            continue
        person["_segment"], person["_experiment_id"], person["_variant_id"] = a.get("segment"), a.get("experiment_id"), a.get("variant_id")
        out.append(person)
    return out


def require_map(ctx):
    """Census goes first: no outreach until the CRM has been mapped (outreach.require_census)."""
    from .agents import census
    if ctx.policy.get("outreach.require_census", True) and not census.latest(ctx):
        raise RuntimeError("Census hasn't mapped this team's CRM yet. Run: roi census run")


def resolve_list_id(ctx, camp: dict) -> str:
    """A campaign names its CRM list by id, or by name (default: "ROI Outreach List"), so a team can
    point ROI at a list without looking up ids. Matching is case-insensitive."""
    if camp.get("crm_list_id"):
        return str(camp["crm_list_id"])
    want = camp["crm_list_name"].strip().lower()
    for l in ctx.crm.lists():
        if (l.get("name") or "").strip().lower() == want:
            return str(l["id"])
    raise ValueError(f"No list named {camp['crm_list_name']!r} in the CRM. Create it (a smart list or saved search) "
                     f"and put the leads for ROI to work in it.")


def lead_kind(camp: dict, person: dict) -> str:
    """seller | buyer | reactivation. kind: auto uses what Census says the list is, then the lead's own tags and stage."""
    kind = camp.get("kind", "seller")
    if kind != "auto":
        return kind
    if person.get("_segment"):
        return SEGMENT_KIND.get(person["_segment"], "reactivation")
    from .agents.census import OUTREACH_KIND
    if camp.get("segment_kind") in OUTREACH_KIND:
        return OUTREACH_KIND[camp["segment_kind"]]
    words = " ".join([*(person.get("tags") or []), person.get("stage") or "", person.get("source") or ""]).lower()
    if "sell" in words or "listing" in words or "valuation" in words:
        return "seller"
    if "buy" in words:
        return "buyer"
    return "reactivation"


def campaign(ctx, name: str) -> dict | None:
    for c in campaigns(ctx):
        if c["name"].lower() == name.lower():
            return c
    return None


def _local_day_start(ctx):
    tz = ZoneInfo(ctx.policy.tz)
    local = ctx.now.astimezone(tz)
    return local.replace(hour=0, minute=0, second=0, microsecond=0)


def sent_today(ctx, name: str | None = None) -> int:
    """Outreach texts that actually went (or would have, in shadow) since local midnight."""
    rows = ctx.db.q("SELECT pr.payload FROM outbox o JOIN proposals pr ON pr.id=o.proposal_id "
                    "WHERE o.organization_id=? AND o.capability='client_message' AND o.at>=? "
                    "AND o.status IN ('sent','shadow_sent','queued') AND pr.payload LIKE '%\"kind\": \"outreach\"%'",
                    (ctx.db.tenant, iso(_local_day_start(ctx))))
    if name is None:
        return len(rows)
    return sum(1 for r in rows if (loads(r["payload"]) or {}).get("campaign") == name)


def _offset(ctx, name: str) -> int:
    r = ctx.db.one("SELECT contact_id FROM seen WHERE organization_id=? AND provider='outreach_offset' AND ref=?",
                   (ctx.db.tenant, name))
    return int(r["contact_id"]) if r and r["contact_id"] else 0


def _set_offset(ctx, name: str, value: int):
    ctx.db.x("INSERT INTO seen(organization_id,provider,ref,contact_id,at) VALUES(?,'outreach_offset',?,?,?) "
             "ON CONFLICT(organization_id,provider,ref) DO UPDATE SET contact_id=excluded.contact_id, at=excluded.at",
             (ctx.db.tenant, name, str(value), iso(ctx.now)))


def _skip_reason(ctx, person: dict, roster_users: set) -> str | None:
    p = ctx.policy
    emails = [e.lower() for e in (person.get("emails") or [])]
    if any(d.lower() in e for e in emails for d in (p.get("outreach.team_email_domains") or [])):
        return "team_member"
    tags = {t.lower() for t in (person.get("tags") or [])}
    if tags & {t.lower() for t in (p.get("outreach.skip_tags") or [])}:
        return "dnc_tag"
    if (person.get("stage") or "").strip().lower() in {x.lower() for x in (p.get("outreach.skip_stages") or [])}:
        return "stage_not_for_outreach"
    if not textable_phone(person):
        return "no_textable_number"
    return None


def _busy_reason(ctx, c: dict) -> str | None:
    if c["suppressed"]:
        return "opted_out"
    if ctx.db.one("SELECT 1 FROM handoffs WHERE contact_id=? AND state IN ('queued','rotating','escalated','accepted')",
                  (c["id"],)):
        return "agent_working_lead"   # Baton is already getting an agent on it
    pu = parse(c["paused_until"])
    if pu and pu > ctx.now:
        return "agent_working_lead"   # an agent touched the lead inside the takeover window
    days = ctx.policy.get("outreach.cooldown_days", 30)
    last = ctx.db.one("SELECT MAX(at) AS at FROM messages WHERE contact_id=? AND direction='out'", (c["id"],))
    if last and last["at"] and parse(last["at"]) > ctx.now - timedelta(days=days):
        return "texted_recently"
    if c["owner"] and not owner_gone_quiet(ctx, c):
        return "agent_working_lead"
    return None


def quiet_days_limit(ctx, c: dict) -> float:
    """The team's own standard (client_care.max_days_without_touch) for this lead's stage."""
    lim = ctx.policy.get("client_care.max_days_without_touch") or {}
    created = parse(c["created_at"])
    if created and created > ctx.now - timedelta(days=7):
        return float(lim.get("new_lead_first_7_days", 2))
    if c["temperature"] == "HOT":
        return float(lim.get("hot_active", 3))
    if c["temperature"] == "WARM":
        return float(lim.get("warm", 7))
    return float(ctx.policy.get("outreach.agent_lead_quiet_days", 14))


def owner_gone_quiet(ctx, c: dict) -> bool:
    """An agent owns the lead, but the lead is past the stage limit with no human activity,
    or the client wrote in and nobody answered within a day."""
    last_h = parse(c["last_human_activity_at"])
    last_in = parse(c["last_inbound_at"])
    if last_in and (not last_h or last_in > last_h) and last_in < ctx.now - timedelta(hours=24):
        return True
    if not last_h:
        return True
    return last_h < ctx.now - timedelta(days=quiet_days_limit(ctx, c))


def run_campaign(ctx, name: str, limit: int | None = None, report: bool = True) -> dict:
    """One pass over a campaign's list. Stops at the smallest of: the campaign's daily budget, the team's
    daily outreach cap, the per-run batch, or the end of the list (the next pass starts at the top)."""
    camp = campaign(ctx, name)
    if not camp:
        raise ValueError(f"No campaign named {name!r} in outreach.campaigns")
    if not ctx.crm:
        raise RuntimeError("No CRM connected for this team (store its API key in the Vault)")
    require_map(ctx)
    p = ctx.policy
    budget = min(int(camp.get("daily_budget", 50)) - sent_today(ctx, camp["name"]),
                 int(p.get("outreach.daily_total_cap", 200)) - sent_today(ctx),
                 int(limit or p.get("outreach.batch_per_run", 20)))
    run = {"id": new_id("run"), "campaign": camp["name"], "kind": camp.get("kind", "seller"),
           "started_at": iso(ctx.now), "mode": p.mode, "budget": max(budget, 0)}
    counts = {"looked_at": 0, "texted": 0, "agent_check_ins": 0, "drafts_need_consent": 0, "held_for_review": 0,
              "blocked": 0, "skipped": {}}
    drafts, texted_ids = [], []
    roster_users = set(atlas.roster_by_crm_user(p))
    list_id = resolve_list_id(ctx, camp) if camp.get("source") != "day_plan" else None
    if camp.get("kind") == "auto" and not camp.get("segment_kind") and list_id:
        from .agents import census
        camp = {**camp, "segment_kind": census.segment_kind(ctx, list_id)}
    offset, page = _offset(ctx, camp["name"]), int(p.get("outreach.page_size", 100))
    attempts_cap = max(budget, 0) * 5  # never page through a whole database in one pass
    while budget > 0 and counts["looked_at"] < attempts_cap:
        people = _page(ctx, camp, list_id, page, offset)
        if not people:
            offset = 0  # end of the list: start over next pass
            break
        for person in people:
            offset += 1
            counts["looked_at"] += 1
            reason = _skip_reason(ctx, person, roster_users)
            if reason:
                counts["skipped"][reason] = counts["skipped"].get(reason, 0) + 1
                continue
            data = to_contact(person, atlas.roster_by_crm_user(p))
            data["phone"] = textable_phone(person)
            cid = atlas.upsert_contact(ctx, data)
            c = ctx.db.contact(cid)
            busy = _busy_reason(ctx, c)
            if busy:
                counts["skipped"][busy] = counts["skipped"].get(busy, 0) + 1
                continue
            if c["owner"]:   # one of our agents owns this lead and it has gone quiet: check in for them
                owner = p.agent(c["owner"]) or {"name": c["owner"]}
                res = sofia.send(ctx, cid, "check_in", extra={"campaign": camp["name"], "owner": c["owner"],
                                                              "agent": owner["name"].split()[0]})
            else:
                res = sofia.send(ctx, cid, "outreach", extra={"campaign": camp["name"], "kind": lead_kind(camp, person),
                                                              "experiment_id": person.get("_experiment_id"),
                                                              "variant_id": person.get("_variant_id")})
            status = (res.get("result") or {}).get("status")
            if res["decision"] == "ALLOW" and status in SENT:
                counts["agent_check_ins" if c["owner"] else "texted"] += 1
                texted_ids.append(cid)
                budget -= 1
                if c["owner"]:
                    _tell_agent(ctx, c)
            elif "NO_SMS_CONSENT" in res["reasons"]:
                counts["drafts_need_consent"] += 1
                drafts.append({"name": f"{c['first_name']} {c['last_name'] or ''}".strip(),
                               "link": person.get("link"), "text": _last_draft(ctx, cid)})
            elif res["decision"] == "REVIEW":
                counts["held_for_review"] += 1
            else:
                counts["blocked"] += 1
                for r in res["reasons"]:
                    counts["skipped"][r.lower()] = counts["skipped"].get(r.lower(), 0) + 1
            if budget <= 0:
                break
    _set_offset(ctx, camp["name"], offset)
    run.update(finished_at=iso(ctx.now), counts=counts, drafts=drafts[:50], texted=texted_ids)
    run["summary"] = summarize_run(ctx, run)
    ctx.db.x("INSERT INTO outreach_runs(id,organization_id,campaign,started_at,finished_at,mode,counts,summary) "
             "VALUES(?,?,?,?,?,?,?,?)", (run["id"], ctx.db.tenant, camp["name"], run["started_at"], run["finished_at"],
                                         run["mode"], dumps({**counts, "drafts": drafts[:50]}), run["summary"]))
    ctx.say("sofia", run["summary"])
    if report:
        send_report(ctx, run["summary"])
    return run


def _tell_agent(ctx, c):
    """Nothing happens behind an agent's back: the owner hears about every check-in on their lead."""
    days = ""
    last_h = parse(c["last_human_activity_at"])
    if last_h:
        days = f" ({int((ctx.now - last_h).total_seconds() // 86400)} days without activity)"
    ctx.propose("insight", "agent_alert", c["id"], {
        "to": c["owner"], "kind": "check_in_notice", "critical": False,
        "text": f"ROI: Sofia checked in with your lead {(c['first_name'] or 'a lead').split()[0]}{days}. "
                f"If they reply, it comes straight to you."})


def _last_draft(ctx, cid) -> str:
    r = ctx.db.one("SELECT payload FROM proposals WHERE contact_id=? AND agent='sofia' ORDER BY created_at DESC LIMIT 1", (cid,))
    return (loads(r["payload"]) or {}).get("text", "") if r else ""


def summarize_run(ctx, run: dict) -> str:
    c = run["counts"]
    skipped = sum(c["skipped"].values())
    shadow = " (shadow: recorded, not sent)" if run["mode"] == "shadow" else ""
    parts = [f"{c['texted']} texted{shadow}"]
    if c.get("agent_check_ins"):
        parts.append(f"{c['agent_check_ins']} check-ins on agents' quiet leads")
    if c["drafts_need_consent"]:
        parts.append(f"{c['drafts_need_consent']} drafts need consent (agent sends)")
    if c["held_for_review"]:
        parts.append(f"{c['held_for_review']} held for review")
    if skipped or c["blocked"]:
        parts.append(f"{skipped} skipped")
    return f"Sofia outreach, {run['campaign']}: " + ", ".join(parts) + f". Looked at {c['looked_at']}."


def report(ctx, since=None) -> dict:
    """What outreach did since local midnight: texts, replies, hot handoffs, opt-outs, drafts waiting."""
    since = since or _local_day_start(ctx)
    runs = ctx.db.q("SELECT * FROM outreach_runs WHERE organization_id=? AND started_at>=? ORDER BY started_at",
                    (ctx.db.tenant, iso(since)))
    touched = {r["contact_id"] for r in ctx.db.q(
        "SELECT pr.contact_id FROM outbox o JOIN proposals pr ON pr.id=o.proposal_id WHERE o.organization_id=? "
        "AND o.at>=? AND o.status IN ('sent','shadow_sent','queued') AND "
        "(pr.payload LIKE '%\"kind\": \"outreach\"%' OR pr.payload LIKE '%\"kind\": \"check_in\"%')",
        (ctx.db.tenant, iso(since)))}
    replied, hot, opted_out = [], [], 0
    for cid in touched:
        c = ctx.db.contact(cid)
        if not c:
            continue
        if ctx.db.one("SELECT 1 FROM messages WHERE contact_id=? AND direction='in' AND at>=?", (cid, iso(since))):
            replied.append(c["first_name"])
        h = ctx.db.one("SELECT owner, state FROM handoffs WHERE contact_id=? AND created_at>=? ORDER BY created_at DESC LIMIT 1",
                       (cid, iso(since)))
        if h:
            hot.append(f"{c['first_name']}" + (f" to {h['owner']}" if h["owner"] else " (rotating)"))
        if c["suppressed"]:
            opted_out += 1
    totals = {"texted": 0, "agent_check_ins": 0, "drafts_need_consent": 0, "held_for_review": 0, "skipped": 0}
    drafts = []
    for r in runs:
        k = loads(r["counts"]) or {}
        totals["texted"] += k.get("texted", 0)
        totals["agent_check_ins"] += k.get("agent_check_ins", 0)
        totals["drafts_need_consent"] += k.get("drafts_need_consent", 0)
        totals["held_for_review"] += k.get("held_for_review", 0)
        totals["skipped"] += sum((k.get("skipped") or {}).values())
        drafts += k.get("drafts", [])
    names = sorted({r["campaign"] for r in runs})
    check_ins = f"{totals['agent_check_ins']} agent check-ins, " if totals["agent_check_ins"] else ""
    line = (f"ROI outreach today ({', '.join(names) or 'no runs'}): {totals['texted']} texted, {check_ins}"
            f"{len(replied)} replied, {len(hot)} hot handed to agents, {opted_out} opted out, "
            f"{totals['drafts_need_consent']} drafts need consent.")
    if hot:
        line += " Hot: " + ", ".join(hot[:5]) + "."
    return {"summary": line, "totals": totals, "replied": replied, "hot": hot, "opted_out": opted_out,
            "drafts": drafts, "runs": len(runs)}


def send_report(ctx, text: str):
    """Text the summary to the people in outreach.report_to (roster ids) through Courier."""
    for who in ctx.policy.get("outreach.report_to") or []:
        ctx.propose("insight", "agent_alert", None, {"to": who, "kind": "outreach_report", "critical": False, "text": text})


def tick(ctx) -> list[dict]:
    """Scheduler hook: run each campaign whose window is open and whose budget is not used up."""
    if not ctx.policy.get("outreach.auto", False) or not ctx.crm:
        return []
    from .agents import census
    if ctx.policy.get("outreach.require_census", True) and not census.latest(ctx):
        return []
    out = []
    for camp in campaigns(ctx):
        window = camp.get("window")
        if window and not in_window(ctx.now, ctx.policy.tz, {"daily": window}):
            continue
        if sent_today(ctx, camp["name"]) >= int(camp.get("daily_budget", 50)):
            continue
        if sent_today(ctx) >= int(ctx.policy.get("outreach.daily_total_cap", 200)):
            break
        last = ctx.db.one("SELECT MAX(started_at) AS at FROM outreach_runs WHERE organization_id=? AND campaign=?",
                          (ctx.db.tenant, camp["name"]))
        gap = int(ctx.policy.get("outreach.minutes_between_runs", 30))
        if last and last["at"] and parse(last["at"]) > ctx.now - timedelta(minutes=gap):
            continue
        out.append(run_campaign(ctx, camp["name"], report=False))
    _maybe_daily_report(ctx)
    return out


def _maybe_daily_report(ctx):
    """Once a day, at outreach.report_at (local), text the day's summary to outreach.report_to."""
    at = ctx.policy.get("outreach.report_at", "18:00")
    local = ctx.now.astimezone(ZoneInfo(ctx.policy.tz))
    h, m = map(int, at.split(":"))
    if (local.hour, local.minute) < (h, m):
        return
    day0 = _local_day_start(ctx)
    if ctx.db.one("SELECT 1 FROM audit WHERE organization_id=? AND action='OUTREACH_REPORT' AND at>=?",
                  (ctx.db.tenant, iso(day0))):
        return
    if not ctx.db.one("SELECT 1 FROM outreach_runs WHERE organization_id=? AND started_at>=?", (ctx.db.tenant, iso(day0))):
        return
    r = report(ctx)
    send_report(ctx, r["summary"])
    ctx.db.audit(ctx.now, "insight", "OUTREACH_REPORT", summary=r["summary"])
