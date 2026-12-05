"""The Oversight team (docs/system/06-oversight-team.md). Internal only: reports to Chato, never contacts a lead, never
writes to a team's CRM.

  Ledger   what did it cost and what did we get? Daily close + summary (only if something needs attention),
           weekly rundown (skills/ops-report). Slows a sending number whose opt-out rate passes the alert line.
  Monitor  is each agent on the right tier, and is quality holding? Daily stats + flags; verdicts on experiments.
  Coach    what should we change? Pre-shift audit, at most 2 new experiments, coaching notes. Drafts only;
           can never touch the protected list (versions.py). Auto-rollback on guardrail breach is always on;
           auto-promotion only after the trust ramp (oversight.coach.auto_promote).
Every number comes from config (routing.*, oversight.*). Recommendations need Chato's approval.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import timedelta
from zoneinfo import ZoneInfo

from ..util import dumps, iso, loads, new_id, parse

SENT = ("sent", "shadow_sent", "crm_triggered")
CAP_EVENTS = ("FABLE_CAP_FALLBACK", "AGENT_DAILY_CAP", "BUDGET_HARD_STOP", "RUNAWAY_AGENT", "FABLE_OUTAGE_FALLBACK")


def _o(ctx, k, d=None):
    return ctx.policy.get(f"oversight.{k}", d)


def _local_bounds(ctx, days_ago: int = 0, span: int = 1):
    tz = ZoneInfo(ctx.policy.tz)
    start = (ctx.now.astimezone(tz) - timedelta(days=days_ago)).replace(hour=0, minute=0, second=0, microsecond=0)
    return start, start + timedelta(days=span)


def _money(x):
    return "n/a" if x is None else f"${x:,.2f}"


# ================================================================== Ledger
def rollup(ctx, start, end) -> dict:
    db, org = ctx.db, ctx.db.tenant
    a, b = iso(start), iso(end)
    calls = db.q("SELECT agent, model, tier, cost_usd, status FROM agent_calls WHERE organization_id=? AND created_at>=? "
                 "AND created_at<?", (org, a, b))
    spend = sum(float(c["cost_usd"] or 0) for c in calls)
    fable = ctx.policy.get("routing.tiers.T1")
    fable_spend = sum(float(c["cost_usd"] or 0) for c in calls if c["model"] == fable)
    by_agent, by_model = defaultdict(float), defaultdict(float)
    for c in calls:
        by_agent[c["agent"]] += float(c["cost_usd"] or 0)
        by_model[c["model"] or "none"] += float(c["cost_usd"] or 0)
    msgs = db.one("SELECT COUNT(*) AS n FROM outbox WHERE organization_id=? AND capability='client_message' AND at>=? AND at<? "
                  "AND status IN ('sent','shadow_sent','crm_triggered')", (org, a, b))["n"]
    replies = db.one("SELECT COUNT(*) AS n FROM messages WHERE organization_id=? AND direction='in' AND at>=? AND at<?",
                     (org, a, b))["n"]
    appts = db.one("SELECT COUNT(*) AS n FROM proposals WHERE organization_id=? AND capability='crm_appointment' "
                   "AND decision='ALLOW' AND created_at>=? AND created_at<?", (org, a, b))["n"]
    optouts = db.one("SELECT COUNT(*) AS n FROM audit WHERE organization_id=? AND action='SUPPRESS' AND at>=? AND at<?",
                     (org, a, b))["n"]
    labeled = db.one("SELECT COUNT(*) AS n FROM census_labels WHERE organization_id=? AND labeled_at>=? AND labeled_at<?",
                     (org, a, b))["n"]
    caps = [r["action"] for r in db.q("SELECT action FROM audit WHERE organization_id=? AND at>=? AND at<? AND action IN ("
                                      + ",".join("?" * len(CAP_EVENTS)) + ")", (org, a, b, *CAP_EVENTS))]
    per = lambda n: (spend / n) if n else None
    return {"spend": round(spend, 4), "fable_spend": round(fable_spend, 4),
            "fable_share_pct": round(100 * fable_spend / spend, 1) if spend else 0.0,
            "by_agent": {k: round(v, 4) for k, v in by_agent.items()}, "by_model": {k: round(v, 4) for k, v in by_model.items()},
            "messages": msgs, "replies": replies, "appointments": appts, "opt_outs": optouts, "leads_analyzed": labeled,
            "cost_per_message": per(msgs), "cost_per_reply": per(replies), "cost_per_appointment": per(appts),
            "cost_per_lead_analyzed": per(labeled), "cap_events": caps, "calls": len(calls)}


def number_optout_rates(ctx, start, end) -> dict:
    """Opt-outs after a text from each sending number, as a % of that number's sends."""
    sends = defaultdict(int)
    opted = defaultdict(int)
    for o in ctx.db.q("SELECT contact_id, detail FROM outbox WHERE organization_id=? AND capability='client_message' "
                      "AND at>=? AND at<? AND status IN ('sent','shadow_sent','crm_triggered')", (ctx.db.tenant, iso(start), iso(end))):
        num = (loads(o["detail"]) or {}).get("from") or "unknown"
        sends[num] += 1
        if ctx.db.one("SELECT 1 FROM contacts WHERE id=? AND suppressed=1", (o["contact_id"],)):
            opted[num] += 1
    return {n: round(100 * opted[n] / sends[n], 1) for n in sends}


def ledger_daily(ctx, days_ago: int = 0) -> dict:
    s, e = _local_bounds(ctx, days_ago)
    r = rollup(ctx, s, e)
    week = rollup(ctx, s - timedelta(days=7), s)
    avg7 = week["spend"] / 7
    alerts = []
    for ev in sorted(set(r["cap_events"])):
        alerts.append(f"{ev.replace('_', ' ').lower()} -> the fallback ran; check whether the cap is set right")
    if avg7 and r["spend"] > float(_o(ctx, "ledger.spike_multiple", 2)) * avg7:
        alerts.append(f"spend {_money(r['spend'])} is over {_o(ctx, 'ledger.spike_multiple', 2)}x the 7-day average "
                      f"{_money(avg7)} -> look for loops or retries")
    if r["fable_share_pct"] > float(ctx.policy.get("routing.guardrails.fable_share_alert_pct", 25)):
        alerts.append(f"Fable is {r['fable_share_pct']}% of spend (alert line "
                      f"{ctx.policy.get('routing.guardrails.fable_share_alert_pct', 25)}%)")
    for agent, cost in r["by_agent"].items():
        if cost >= float(_o(ctx, "ledger.no_output_min_usd", 1.0)) and agent in ("sofia", "outreach") and r["messages"] == 0:
            alerts.append(f"{agent} spent {_money(cost)} with no messages out")
    line = float(ctx.policy.get("routing.outreach.opt_out_rate_alert_pct", 2.0))
    min_sends = int(_o(ctx, "ledger.opt_out_min_sends", 20))
    for num, rate in number_optout_rates(ctx, s, e).items():
        n_sends = ctx.db.one("SELECT COUNT(*) AS n FROM outbox WHERE organization_id=? AND at>=? AND at<? AND detail LIKE ?",
                             (ctx.db.tenant, iso(s), iso(e), f'%"from": "{num}"%'))["n"]
        if rate > line and n_sends >= min_sends:
            alerts.append(f"opt-out rate {rate}% on {num} (line {line}%) -> number slowed to half its daily cap")
            ctx.db.x("DELETE FROM number_health WHERE organization_id=? AND number=?", (ctx.db.tenant, num))
            ctx.db.x("INSERT INTO number_health(organization_id,number,status,reason,until,updated_at) VALUES(?,?,?,?,?,?)",
                     (ctx.db.tenant, num, "slowed", f"opt-out rate {rate}%",
                      iso(ctx.now + timedelta(days=int(_o(ctx, "ledger.slow_days", 3)))), iso(ctx.now)))
    day = s.date().isoformat()
    if alerts:
        text = "\n".join([f"ROI DAILY · {day}",
                          f"Spend {_money(r['spend'])} (7-day avg {_money(avg7)}) · Fable {r['fable_share_pct']}% · "
                          f"Msgs {r['messages']} · Replies {r['replies']} · Appts {r['appointments']} · "
                          f"$/appt {_money(r['cost_per_appointment'])}"] + [f"⚠ {a}" for a in alerts])
    else:
        text = f"ROI DAILY · {day} · All clear · {_money(r['spend'])} · {r['appointments']} appts"
    ctx.db.audit(ctx.now, "ledger", "LEDGER_DAILY", day=day, rollup=r, alerts=alerts)
    return {"day": day, "rollup": r, "alerts": alerts, "text": text, "avg7": avg7}


def ledger_weekly(ctx) -> dict:
    s, e = _local_bounds(ctx, 7, 7)
    r, prev = rollup(ctx, s, e), rollup(ctx, s - timedelta(days=7), s)
    chg = lambda a, b: "n/a" if not b else f"{(a - b) / b * 100:+.1f}%"
    exps = ctx.db.q("SELECT status FROM experiments WHERE (organization_id IS NULL OR organization_id=?) AND "
                    "(decided_at IS NULL OR decided_at>=?)", (ctx.db.tenant, iso(s)))
    ec = Counter(x["status"] for x in exps)
    esc = ctx.db.q("SELECT escalation_reason AS r, COUNT(*) AS n FROM agent_calls WHERE organization_id=? AND escalated "
                   "AND created_at>=? AND created_at<? GROUP BY escalation_reason ORDER BY n DESC", (ctx.db.tenant, iso(s), iso(e)))
    rec = [loads(x["detail"]) for x in ctx.db.q("SELECT detail FROM audit WHERE organization_id=? AND action='MONITOR_FLAG' "
                                                 "AND at>=?", (ctx.db.tenant, iso(s)))]
    lines = [f"ROI WORKFORCE · WEEK OF {s.date().isoformat()}", "", "TOTALS",
             f"Spend {_money(r['spend'])} (vs last wk {chg(r['spend'], prev['spend'])}) · Fable share {r['fable_share_pct']}%",
             f"Messages {r['messages']} · Replies {r['replies']} ({(100 * r['replies'] / r['messages']) if r['messages'] else 0:.1f}%) · "
             f"Appointments {r['appointments']} · Cost/appt {_money(r['cost_per_appointment'])}", "",
             "BY TEAM", f"{ctx.db.tenant} | {_money(r['spend'])} | {r['appointments']} | {_money(r['cost_per_appointment'])} | "
                        f"opt-outs {r['opt_outs']}", "", "BY AGENT"]
    lines += [f"{a} | {_money(c)}" for a, c in sorted(r["by_agent"].items(), key=lambda x: -x[1])] or ["none"]
    lines += ["", "ESCALATIONS", f"total {sum(x['n'] for x in esc)} · top reasons "
              + (", ".join(f"{x['r']} {x['n']}" for x in esc[:3]) or "none"), "", "EXPERIMENTS (from Coach)",
              f"running {ec.get('running', 0)} · promoted {ec.get('promoted', 0)} · rolled back {ec.get('rolled_back', 0)} · "
              f"proposed {ec.get('proposed', 0)}", "", "ALERTS"]
    lines += [f"- {e2}" for e2 in sorted(set(r["cap_events"]))] or ["- none"]
    lines += ["", "NEEDS YOUR APPROVAL"]
    lines += [f"{i}. {x.get('agent')} · {x.get('change')} · {x.get('evidence')} · confidence {x.get('confidence')}"
              for i, x in enumerate(rec[:5], 1)] or ["nothing this week"]
    text = "\n".join(lines)
    ctx.db.audit(ctx.now, "ledger", "LEDGER_WEEKLY", week=s.date().isoformat(), rollup=r)
    return {"rollup": r, "text": text}


# ================================================================== Monitor
def monitor_daily(ctx) -> dict:
    p = lambda k, d: _o(ctx, f"monitor.{k}", d)
    since7 = iso(ctx.now - timedelta(days=7))
    rows = ctx.db.q("SELECT agent, tier, task_type, success, escalated, escalation_reason, qa_score, outcome FROM agent_calls "
                    "WHERE organization_id=? AND created_at>=?", (ctx.db.tenant, since7))
    groups = defaultdict(list)
    for r in rows:
        groups[(r["agent"], r["tier"], r["task_type"])].append(r)
    stats = {}
    for k, g in groups.items():
        n = len(g)
        stats["|".join(map(str, k))] = {
            "n": n, "success_rate": round(sum(1 for x in g if x["success"]) / n, 3),
            "escalation_rate": round(sum(1 for x in g if x["escalated"]) / n, 3),
            "reply_rate": round(sum(1 for x in g if x["outcome"] == "reply") / n, 3),
            "top_escalations": Counter(x["escalation_reason"] for x in g if x["escalation_reason"]).most_common(3)}
    flags = []
    min_n = int(p("min_sample", 50))
    by_task = defaultdict(dict)
    for key, st in stats.items():
        agent, tier, task = key.split("|")
        by_task[(agent, task)][tier] = st
    for (agent, task), tiers in by_task.items():
        hi, lo = tiers.get("T1"), tiers.get("T2")
        if hi and lo and hi["n"] >= min_n and lo["n"] >= min_n and hi["success_rate"] <= lo["success_rate"] \
                and hi["reply_rate"] <= lo["reply_rate"]:
            flags.append({"agent": agent, "change": f"DEMOTE {task}: T1 shows no gain over T2",
                          "evidence": f"T1 n={hi['n']} success {hi['success_rate']}, T2 n={lo['n']} success {lo['success_rate']}",
                          "confidence": "med"})
        for tier, st in tiers.items():
            if st["n"] >= int(p("min_sample_escalation", 20)) and st["escalation_rate"] > float(p("promote_escalation_rate", 0.30)):
                flags.append({"agent": agent, "change": f"PROMOTE {task} from {tier}: escalating {st['escalation_rate']:.0%} of calls",
                              "evidence": f"n={st['n']}, top reasons {st['top_escalations']}", "confidence": "med"})
    for f in flags:
        ctx.db.audit(ctx.now, "monitor", "MONITOR_FLAG", **f)
    verdicts = [experiment_verdict(ctx, e) for e in ctx.db.q(
        "SELECT * FROM experiments WHERE status='running' AND (organization_id IS NULL OR organization_id=?)", (ctx.db.tenant,))]
    return {"stats": stats, "flags": flags, "verdicts": verdicts}


def _arm(ctx, exp_id: str, variant: str) -> dict:
    """Sends, replies, appointments and opt-outs for one arm of an experiment."""
    rows = ctx.db.q("SELECT o.contact_id, o.at FROM outbox o JOIN proposals pr ON pr.id=o.proposal_id "
                    "WHERE o.organization_id=? AND o.capability='client_message' AND o.status IN ('sent','shadow_sent','crm_triggered') "
                    "AND pr.payload LIKE ? AND pr.payload LIKE ?",
                    (ctx.db.tenant, f'%"experiment_id": "{exp_id}"%', f'%"variant_id": "{variant}"%'))
    sends = len(rows)
    ids = [r["contact_id"] for r in rows]
    replied = opted = appts = 0
    for r in rows:
        if ctx.db.one("SELECT 1 FROM messages WHERE contact_id=? AND direction='in' AND at>?", (r["contact_id"], r["at"])):
            replied += 1
        if ctx.db.one("SELECT 1 FROM contacts WHERE id=? AND suppressed=1", (r["contact_id"],)):
            opted += 1
        if ctx.db.one("SELECT 1 FROM proposals WHERE contact_id=? AND capability='crm_appointment' AND decision='ALLOW'",
                      (r["contact_id"],)):
            appts += 1
    rate = lambda x: (x / sends) if sends else 0.0
    return {"sends": sends, "reply_rate": rate(replied), "appointment_rate": rate(appts), "opt_out_rate": rate(opted),
            "contacts": len(set(ids))}


def experiment_verdict(ctx, e) -> dict:
    test, ctrl = _arm(ctx, e["id"], "test"), _arm(ctx, e["id"], "control")
    mult = float(_o(ctx, "experiments.guardrail_multiple", 1.5))
    breach = ctrl["sends"] and test["sends"] >= int(_o(ctx, "experiments.guardrail_min_sends", 20)) and \
        test["opt_out_rate"] > max(ctrl["opt_out_rate"], float(_o(ctx, "experiments.opt_out_floor", 0.01))) * mult
    started = parse(e["created_at"])
    enough = (test["sends"] >= int(e["min_sample"]) and ctrl["sends"] >= int(e["min_sample"])) or \
        (started and started < ctx.now - timedelta(days=int(_o(ctx, "experiments.max_days", 14))))
    metric = e["primary_metric"].replace("_rate", "") + "_rate" if not e["primary_metric"].endswith("_rate") else e["primary_metric"]
    if breach:
        verdict = "rollback"
    elif not enough:
        verdict = "keep_running"
    else:
        verdict = "promote" if test.get(metric, 0) > ctrl.get(metric, 0) else "rollback"
    return {"experiment_id": e["id"], "verdict": verdict, "guardrail_breach": bool(breach), "test": test, "control": ctrl}


# ================================================================== Coach
def coach_morning(ctx) -> dict:
    """Audit yesterday, act on Monitor's verdicts within Coach's autonomy, propose at most 2 experiments, write notes."""
    s, e = _local_bounds(ctx, 1)
    actions = []
    auto_promote = bool(_o(ctx, "coach.auto_promote", False))   # off for the first weeks (trust ramp)
    for v in [experiment_verdict(ctx, x) for x in ctx.db.q(
            "SELECT * FROM experiments WHERE status='running' AND (organization_id IS NULL OR organization_id=?)", (ctx.db.tenant,))]:
        exp = ctx.db.one("SELECT * FROM experiments WHERE id=?", (v["experiment_id"],))
        if v["verdict"] == "rollback":   # always allowed: it moves back to what was already approved
            _decide(ctx, exp, "rolled_back", v)
            actions.append(f"rolled back {exp['id']}" + (" (guardrail breach)" if v["guardrail_breach"] else ""))
        elif v["verdict"] == "promote":
            if exp["autonomy"] == "auto" and auto_promote:
                if exp["test_version"]:
                    raise_if_protected(ctx, exp["test_version"])
                    from ..versions import activate
                    activate(ctx, exp["test_version"], "auto-promotion (trust ramp on)")
                _decide(ctx, exp, "promoted", v)
                actions.append(f"promoted {exp['id']}")
            else:
                ctx.db.audit(ctx.now, "coach", "NEEDS_APPROVAL", experiment=exp["id"], verdict=v)
                actions.append(f"{exp['id']} won; waiting for Chato to approve the promotion")
    # audit yesterday: replies by send hour and by segment, to find one change worth testing
    sent = ctx.db.q("SELECT o.contact_id, o.at, pr.payload FROM outbox o JOIN proposals pr ON pr.id=o.proposal_id WHERE "
                    "o.organization_id=? AND o.capability='client_message' AND o.at>=? AND o.at<? AND o.status IN "
                    "('sent','shadow_sent','crm_triggered')", (ctx.db.tenant, iso(s), iso(e)))
    by_kind = defaultdict(lambda: [0, 0])
    for r in sent:
        k = (loads(r["payload"]) or {}).get("kind")
        by_kind[k][0] += 1
        if ctx.db.one("SELECT 1 FROM messages WHERE contact_id=? AND direction='in' AND at>?", (r["contact_id"], r["at"])):
            by_kind[k][1] += 1
    running = ctx.db.one("SELECT COUNT(*) AS n FROM experiments WHERE status IN ('running','proposed') AND "
                         "(organization_id IS NULL OR organization_id=?)", (ctx.db.tenant,))["n"]
    proposals = []
    room = max(0, int(_o(ctx, "coach.max_new_experiments", 2)) - 0) if running < int(_o(ctx, "coach.max_open_experiments", 4)) else 0
    for _ in range(room):
        idea = _idea(ctx, by_kind, proposals)
        if not idea:
            break
        proposals.append(propose_experiment(ctx, **idea))
    notes = _notes(ctx, by_kind)
    digest = "\n".join([f"ROI COACH · {s.date().isoformat()}",
                        "Changed: " + ("; ".join(actions) or "nothing"),
                        "Proposed: " + ("; ".join(p_["hypothesis"] for p_ in proposals) or "nothing new"),
                        "Notes for today: " + (" ".join(notes) or "none")])
    ctx.db.audit(ctx.now, "coach", "COACH_MORNING", actions=actions, proposed=[p_["id"] for p_ in proposals], notes=notes)
    return {"actions": actions, "proposals": proposals, "notes": notes, "text": digest}


def raise_if_protected(ctx, version_id):
    from ..versions import VersionError
    v = ctx.db.one("SELECT protected FROM prompt_versions WHERE id=?", (version_id,))
    if v and v["protected"]:
        raise VersionError("Coach cannot promote a protected version")


def _decide(ctx, exp, status, verdict):
    ctx.db.x("UPDATE experiments SET status=?, result=?, decided_at=? WHERE id=?", (status, dumps(verdict), iso(ctx.now), exp["id"]))
    ctx.db.audit(ctx.now, "coach", f"EXPERIMENT_{status.upper()}", experiment=exp["id"], verdict=verdict)


def _idea(ctx, by_kind, already) -> dict | None:
    """Deterministic first: test the weakest-replying outreach segment's weight. With a model, Fable designs it."""
    done = {p_["change_target"] for p_ in already}
    weights = (ctx.policy.get("census.weights") or {}).get("segment") or {}
    for seg in ("past_client", "sphere", "investor"):
        target = f"segment:{seg}"
        if target in done or ctx.db.one("SELECT 1 FROM experiments WHERE change_target=? AND status IN ('proposed','running')", (target,)):
            continue
        return {"hypothesis": f"Raising the {seg.replace('_', ' ')} weight puts more reachable {seg.replace('_', ' ')} "
                              f"contacts in the day plan and lifts appointments without raising opt-outs",
                "change_target": target, "control_version": f"census.weights.segment.{seg}={weights.get(seg)}",
                "test_version": None, "autonomy": "auto"}
    return None


def propose_experiment(ctx, hypothesis, change_target, control_version=None, test_version=None, autonomy="needs_chato") -> dict:
    """Coach files experiments as 'proposed'. Low-risk ones (weights, timing, approved variants) can start on their own
    once the trust ramp is on; anything else waits for Chato."""
    if test_version:
        raise_if_protected(ctx, test_version)
    eid = new_id("exp")
    row = {"id": eid, "hypothesis": hypothesis, "change_target": change_target, "control_version": control_version,
           "test_version": test_version, "traffic_pct": int(ctx.policy.get("routing.outreach.explore_share_pct", 20)),
           "min_sample": int(_o(ctx, "experiments.min_sample", 100)), "primary_metric": "appointment_rate",
           "guardrail_metrics": ["opt_out_rate", "complaint_rate", "qa_score"], "autonomy": autonomy}
    start = "running" if (autonomy == "auto" and _o(ctx, "coach.auto_start", False)) else "proposed"
    ctx.db.x("INSERT INTO experiments(id,organization_id,created_at,hypothesis,change_target,control_version,test_version,"
             "traffic_pct,min_sample,primary_metric,guardrail_metrics,autonomy,status) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
             (eid, ctx.db.tenant, iso(ctx.now), hypothesis, change_target, control_version, test_version, row["traffic_pct"],
              row["min_sample"], row["primary_metric"], dumps(row["guardrail_metrics"]), autonomy, start))
    ctx.db.audit(ctx.now, "coach", "EXPERIMENT_PROPOSED", experiment=eid, status=start)
    return {**row, "status": start}


def approve_experiment(ctx, exp_id: str, by: str, action: str = "start") -> str:
    """Chato's call: start a proposed experiment, promote a winner, or stop one."""
    if not by or by.lower() == "coach":
        raise ValueError("An approval needs a person's name")
    status = {"start": "running", "promote": "promoted", "stop": "stopped"}[action]
    exp = ctx.db.one("SELECT * FROM experiments WHERE id=?", (exp_id,))
    if not exp:
        raise ValueError(f"No experiment {exp_id}")
    if action == "promote" and exp["test_version"]:
        from ..versions import activate
        activate(ctx, exp["test_version"], by)
    ctx.db.x("UPDATE experiments SET status=?, decided_at=? WHERE id=?",
             (status, iso(ctx.now) if action != "start" else None, exp_id))
    ctx.db.audit(ctx.now, "chato", f"EXPERIMENT_{action.upper()}", experiment=exp_id, by=by)
    return status


def _notes(ctx, by_kind) -> list[str]:
    notes = []
    for k, (n, rep) in sorted(by_kind.items(), key=lambda x: -x[1][0]):
        if n >= int(_o(ctx, "coach.note_min_sends", 10)):
            notes.append(f"{(k or 'texts').replace('_', ' ')}: {rep}/{n} replied yesterday.")
    return notes[:3]


# ================================================================== schedule + delivery
def report(ctx, agent: str, text: str):
    """Internal reports go to Chato (oversight.report_to), never to a lead."""
    for who in _o(ctx, "report_to") or ctx.policy.get("insight.report_to") or []:
        ctx.propose(agent, "agent_alert", None, {"to": who, "kind": f"{agent}_report", "critical": False, "text": text[:1500]})


def _due(ctx, action: str, at: str, weekday: int | None = None) -> bool:
    tz = ZoneInfo(ctx.policy.tz)
    local = ctx.now.astimezone(tz)
    if weekday is not None and local.weekday() != weekday:
        return False
    hh, mm = map(int, at.split(":"))
    mark = local.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if local < mark:
        return False
    r = ctx.db.one("SELECT at FROM audit WHERE organization_id=? AND action=? ORDER BY id DESC LIMIT 1", (ctx.db.tenant, action))
    return not r or parse(r["at"]) < mark


def tick(ctx):
    if _due(ctx, "COACH_MORNING", _o(ctx, "coach.at", "05:00")):
        out = coach_morning(ctx)
        if out["actions"] or out["proposals"]:
            report(ctx, "coach", out["text"])
    if _due(ctx, "LEDGER_DAILY", _o(ctx, "ledger.daily_at", "21:00")):
        out = ledger_daily(ctx)
        if out["alerts"] or _o(ctx, "ledger.send_all_clear", True):
            report(ctx, "ledger", out["text"])
    if _due(ctx, "LEDGER_WEEKLY", _o(ctx, "ledger.weekly_at", "05:30"), weekday=int(_o(ctx, "ledger.weekly_day", 0))):
        report(ctx, "ledger", ledger_weekly(ctx)["text"])
    if _due(ctx, "MONITOR_DAILY", _o(ctx, "monitor.at", "05:15")):
        out = monitor_daily(ctx)
        ctx.db.audit(ctx.now, "monitor", "MONITOR_DAILY", flags=len(out["flags"]), verdicts=out["verdicts"])
        if out["flags"]:
            report(ctx, "monitor", "ROI MONITOR\n" + "\n".join(
                f"- {f['agent']}: {f['change']} ({f['evidence']}, confidence {f['confidence']})" for f in out["flags"]))
