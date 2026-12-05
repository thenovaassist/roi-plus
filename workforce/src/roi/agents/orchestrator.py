"""The Orchestrator (command center): plans each team's day at ~7 AM and assigns work. It never messages a lead.

Inputs: today's ROI Outreach List from Census, yesterday's results, running experiments, the team's caps and
sending-number health. Output: day_plans (JSON, schema in docs/system/agents/orchestrator.md) and a 5-line summary
for the dashboard and the morning report.

Rules:
  - top-down from the Outreach List until the day's cap, never above it (caps are never raised here)
  - the explore share (routing.outreach.explore_share_pct, default 20%) goes to running experiments exactly as Coach set
  - Census older than orchestrator.census_stale_hours: a reduced plan (replies and hot leads only) and an alert
  - the compliance gate still decides every send; the plan only says who is worth trying today
"""
from __future__ import annotations

from datetime import timedelta
from zoneinfo import ZoneInfo

from ..util import dumps, iso, loads, parse


def _today(ctx):
    return ctx.now.astimezone(ZoneInfo(ctx.policy.tz)).date().isoformat()


def plan(ctx, force: bool = False) -> dict:
    from . import census_labels
    from .compliance import number_status, send_route
    p, day = ctx.policy, _today(ctx)
    existing = ctx.db.one("SELECT plan FROM day_plans WHERE organization_id=? AND plan_date=?", (ctx.db.tenant, day))
    if existing and not force:
        return loads(existing["plan"])
    notes, reduced = [], False
    run = census_labels.latest_run(ctx)
    stale_h = int(p.get("orchestrator.census_stale_hours", 48))
    if not run or parse(run["created_at"]) < ctx.now - timedelta(hours=stale_h):
        reduced = True
        notes.append(f"Census is older than {stale_h} h or missing: reduced plan, replies and hot leads only")
        ctx.db.audit(ctx.now, "orchestrator", "REDUCED_PLAN", reason="census_stale")
    # capacity: the team cap, and each sending number's cap (halved when slowed, zero when paused)
    per_num = int(p.get("routing.outreach.per_number_daily_send_cap", 60))
    if send_route(ctx) == "twilio_branded":
        numbers = [p.get("courier.twilio.clients_from") or "twilio:unset"]
    else:
        numbers = [a.get("crm_number") or f"agent:{a['id']}" for a in p.agents(lead_on_only=False)] or ["agent:unassigned"]
    caps = {}
    for n in numbers:
        st = number_status(ctx, n)
        caps[n] = 0 if st == "paused" else per_num // 2 if st == "slowed" else per_num
        if st != "ok":
            notes.append(f"Number {n} is {st}")
    total = 0 if reduced else min(int(p.get("outreach.daily_total_cap", 200)), sum(caps.values()))
    lst = [] if reduced else census_labels.outreach_list(ctx, limit=total * 3 + 10)
    exps = ctx.db.q("SELECT * FROM experiments WHERE status='running' AND (organization_id IS NULL OR organization_id=?)",
                    (ctx.db.tenant,))
    explore_n = round(total * int(p.get("routing.outreach.explore_share_pct", 20)) / 100) if exps else 0
    exploit_n = total - explore_n
    assignments, used = [], set()
    for r in lst:
        if len(assignments) >= exploit_n:
            break
        assignments.append({"lead_id": r["crm_id"], "agent": "outreach", "priority": len(assignments) + 1,
                            "reason": r["reason"], "segment": r["segment"], "experiment_id": None, "variant_id": None})
        used.add(r["crm_id"])
    # explore: split evenly across running experiments; a "segment:<name>" target draws from that segment
    if explore_n:
        per = max(1, explore_n // len(exps))
        for e in exps:
            target = e["change_target"]
            pool = [r for r in lst if r["crm_id"] not in used and
                    (not target.startswith("segment:") or r["segment"] == target.split(":", 1)[1])]
            for i, r in enumerate(pool[:per]):
                assignments.append({"lead_id": r["crm_id"], "agent": "outreach", "priority": len(assignments) + 1,
                                    "reason": r["reason"], "segment": r["segment"], "experiment_id": e["id"],
                                    "variant_id": "test" if i % 2 == 0 else "control"})
                used.add(r["crm_id"])
    hot = ctx.db.one("SELECT COUNT(*) AS n FROM handoffs WHERE organization_id=? AND state IN ('queued','rotating','escalated')",
                     (ctx.db.tenant,))["n"]
    body = {"date": day, "team_id": ctx.db.tenant, "assignments": assignments, "caps": {"per_number": caps},
            "notes": notes, "reduced": reduced, "explore_share": explore_n, "hot_handoffs_open": hot}
    seg = {}
    for a in assignments:
        seg[a["segment"]] = seg.get(a["segment"], 0) + 1
    summary = "\n".join([
        f"Plan for {day}: {len(assignments)} outreach texts planned (cap {total}).",
        "By segment: " + (", ".join(f"{k.replace('_', ' ')} {v}" for k, v in sorted(seg.items(), key=lambda x: -x[1])) or "none"),
        f"Experiments: {len(exps)} running, {explore_n} sends reserved.",
        f"Hot handoffs open: {hot}. Replies are answered in real time all day.",
        "Notes: " + ("; ".join(notes) if notes else "none")])
    ctx.db.x("DELETE FROM day_plans WHERE organization_id=? AND plan_date=?", (ctx.db.tenant, day))
    ctx.db.x("INSERT INTO day_plans(organization_id,plan_date,plan,summary,reduced,created_at) VALUES(?,?,?,?,?,?)",
             (ctx.db.tenant, day, dumps(body), summary, bool(reduced), iso(ctx.now)))
    ctx.db.audit(ctx.now, "orchestrator", "DAY_PLAN", date=day, assignments=len(assignments), reduced=reduced)
    ctx.say("orchestrator", summary.replace("\n", " | "))
    return body


def today(ctx) -> dict | None:
    r = ctx.db.one("SELECT plan FROM day_plans WHERE organization_id=? AND plan_date=?", (ctx.db.tenant, _today(ctx)))
    return loads(r["plan"]) if r else None


def tick(ctx):
    """Scheduler hook: the day's plan at orchestrator.plan_at (team-local), once."""
    if today(ctx):
        return
    tz = ZoneInfo(ctx.policy.tz)
    hh, mm = map(int, str(ctx.policy.get("orchestrator.plan_at", "07:00")).split(":"))
    if ctx.now.astimezone(tz) >= ctx.now.astimezone(tz).replace(hour=hh, minute=mm, second=0, microsecond=0):
        plan(ctx)
