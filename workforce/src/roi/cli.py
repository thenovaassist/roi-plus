"""roi command line.

  roi simulate [scenario ...]        watch leads move through the pipeline (no real effects)
  roi roy start [--answers f.yaml]   Roy interviews a new team and writes its settings
  roi roy approve --by NAME          approve Roy's draft settings
  roi roy mls                        set up the brokerage's licensed MLS feed (token goes to the Vault, hidden)
  roi vault set NAME | list | revoke NAME | log
  roi crm whoami                     test the team's CRM key (read-only). `roi fub ...` still works
  roi crm pull --limit 25            read recent CRM people into ROI (shadow, no writes)
  roi census run                     map the CRM: lists, ponds, stages, pipelines, labels, top opportunities
  roi census show                    the latest CRM map
  roi census research                learn the CRM itself: what the key can do, and each agent's route
  roi census routes                  the latest CRM profile and routes
  roi census approve --campaign NAME --by NAME   (or --all) let Sofia work a campaign Census recommended
  roi census labels [--incremental]  label every contact and rebuild the ROI Outreach List
  roi plan [--force]                 the Orchestrator's day plan (who gets contacted today, within caps)
  roi ledger [--weekly]              cost and output: today's summary or the weekly rundown
  roi monitor                        tier and quality flags, experiment verdicts
  roi coach                          the pre-shift audit: rollbacks, proposals, notes
  roi experiments list | start ID --by NAME | promote ID --by NAME | stop ID --by NAME
  roi versions seed | list | activate ID --by NAME
  roi cma "123 Main St" [--radius 1] [--email-me you@x.com] [--to client@x.com]   build a branded CMA now
  roi outreach lists                 the CRM's lists (smart lists), with ids for outreach.campaigns
  roi outreach run --campaign NAME   one Sofia outreach pass now, then its summary
  roi outreach report                what outreach did today: texted, replies, hot handoffs, drafts
  roi doctor                         preflight for a server: database, keys, config, what's still blocking live
  roi run [--once] [--interval 30]   process one team's events and timers (single process)
  roi work [--workers 4]             always-on worker pool for every team (needs ROI_DATABASE_URL, Postgres)
  roi desk list|show|approve|reject [ID] --by NAME   work the draft-only agents filed for review
  roi report                         Insight report from the local database
  roi trace CONTACT_ID               everything ROI did for one contact
  roi queue                          proposals waiting for human review
  roi accept HANDOFF_ID AGENT        record an agent accepting a handoff (manual testing)
  roi kill on|off [--level global --key *]
  roi fubui login | inspect --person ID | test --person ID --text "..."   FUB screen-sender setup
  roi dashboard [--demo] [--port 8787]   live floor view in the browser
  roi dashboard --record day.html        save a simulated day as a replay page
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
import time

import yaml

from . import roy, sim
from .agents import insight, maestro
from .config import Policy, tenant_dir
from .context import Ctx
from .db import DB
from .llm import LLM
from .util import Clock, iso
from .vault import Vault, VaultError


def _ctx(tenant: str, with_crm=False) -> Ctx:
    policy = Policy.load(tenant)
    vault = Vault(tenant)
    key = None
    try:
        key = vault.get("ANTHROPIC_API_KEY", "nova")
    except VaultError:
        pass
    llm = LLM(key, policy.get("model_routing.models", {}))
    target = os.environ.get("ROI_DATABASE_URL") or (tenant_dir(tenant) / "roi.db")
    ctx = Ctx(db=DB(target, tenant), policy=policy, clock=Clock(), llm=llm, vault=vault)
    if with_crm:
        from .crm import connect
        ctx.crm = connect(policy, vault)
        if ctx.crm is None:
            sys.exit("No CRM key stored for this team. Run: roi vault set FUB_API_KEY (or the key for crm.provider)")
    return ctx


def _print_log(ctx, since=0):
    print(sim.render_log(ctx, ctx.policy.tz, since))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="roi", description="ROI AI Workforce v0.1 (shadow mode)")
    ap.add_argument("--tenant", default=os.environ.get("ROI_TENANT", "lightbourn-group"))
    sp = ap.add_subparsers(dest="cmd", required=True)

    s = sp.add_parser("simulate"); s.add_argument("scenarios", nargs="*"); s.add_argument("--llm", action="store_true")
    s.add_argument("--no-report", action="store_true")
    r = sp.add_parser("roy"); r.add_argument("action", choices=["start", "approve", "status", "mls"])
    r.add_argument("--answers"); r.add_argument("--by", default="")
    v = sp.add_parser("vault"); v.add_argument("action", choices=["set", "list", "revoke", "log"]); v.add_argument("name", nargs="?")
    for name in ("crm", "fub"):
        f = sp.add_parser(name); f.add_argument("action", choices=["whoami", "pull"]); f.add_argument("--limit", type=int, default=25)
    cm = sp.add_parser("cma"); cm.add_argument("address"); cm.add_argument("--radius", type=float)
    cm.add_argument("--email-me"); cm.add_argument("--to", action="append", default=[])
    cm.add_argument("--out", help="also save the PDF here")
    ce = sp.add_parser("census"); ce.add_argument("action", choices=["run", "show", "approve", "research", "routes", "labels"])
    ce.add_argument("--incremental", action="store_true")
    pl = sp.add_parser("plan"); pl.add_argument("--force", action="store_true")
    lg = sp.add_parser("ledger"); lg.add_argument("--weekly", action="store_true")
    sp.add_parser("monitor"); sp.add_parser("coach"); sp.add_parser("doctor")
    ex = sp.add_parser("experiments"); ex.add_argument("action", choices=["list", "start", "promote", "stop"])
    ex.add_argument("id", nargs="?"); ex.add_argument("--by", default="")
    vs = sp.add_parser("versions"); vs.add_argument("action", choices=["seed", "list", "activate"])
    vs.add_argument("id", nargs="?"); vs.add_argument("--by", default="")
    ce.add_argument("--campaign"); ce.add_argument("--all", action="store_true"); ce.add_argument("--by", default="")
    ce.add_argument("--sample", type=int)
    dk = sp.add_parser("desk"); dk.add_argument("action", choices=["list", "show", "approve", "reject"])
    dk.add_argument("id", nargs="?"); dk.add_argument("--by", default=""); dk.add_argument("--agent"); dk.add_argument("--status")
    o = sp.add_parser("outreach"); o.add_argument("action", choices=["lists", "run", "report"])
    o.add_argument("--campaign"); o.add_argument("--limit", type=int)
    wk = sp.add_parser("work"); wk.add_argument("--workers", type=int, default=int(os.environ.get("ROI_WORKERS", "4")))
    wk.add_argument("--tick", type=float, default=30, help="seconds between timer runs")
    rn = sp.add_parser("run"); rn.add_argument("--once", action="store_true"); rn.add_argument("--interval", type=int, default=30)
    sp.add_parser("report")
    t = sp.add_parser("trace"); t.add_argument("contact_id")
    sp.add_parser("queue")
    a = sp.add_parser("accept"); a.add_argument("handoff_id"); a.add_argument("agent")
    k = sp.add_parser("kill"); k.add_argument("state", choices=["on", "off"])
    k.add_argument("--level", default="global"); k.add_argument("--key", default="*")
    k.add_argument("--all-teams", action="store_true", help="platform-wide switch (every team)")
    fu = sp.add_parser("fubui"); fu.add_argument("action", choices=["login", "inspect", "test"])
    fu.add_argument("--person"); fu.add_argument("--text", default="Test from ROI. Please ignore.")
    fu.add_argument("--show", action="store_true", help="run the browser visibly")
    d = sp.add_parser("dashboard"); d.add_argument("--demo", action="store_true"); d.add_argument("--port", type=int, default=8787)
    d.add_argument("--speed", type=float, default=2.0, help="demo: simulated minutes per real second")
    d.add_argument("--record", help="write a replay page to this path and exit")
    args = ap.parse_args(argv)

    if args.cmd == "fubui":
        from .fub_ui import FubUISender
        policy = Policy.load(args.tenant)
        snd = FubUISender(policy, headless=not args.show)
        if args.action == "login":
            snd.login(); print("Session saved. The screen-sender will reuse it.")
        elif args.action == "inspect":
            if not args.person: sys.exit("--person FUB_PERSON_ID required")
            print("Screenshot:", snd.inspect(args.person)); snd.close()
        else:
            if not args.person: sys.exit("--person FUB_PERSON_ID required")
            ctx = _ctx(args.tenant, with_crm=True)
            person = ctx.crm.person(args.person)
            phones = {p.get("number") for p in person.get("phones", [])}
            from .agents.atlas import _norm_phone
            phones = {_norm_phone(x) for x in phones if x}
            safe = set(policy.get("fub_ui.safe_list", []) or [])
            if not phones & safe:
                sys.exit(f"Refused: this person's number is not on fub_ui.safe_list {sorted(safe)}")
            res = snd.send(args.person, args.text, "test"); snd.close()
            print(res)
        return

    if args.cmd == "dashboard":
        from . import dashboard
        if args.record:
            n = dashboard.record(args.record)
            print(f"Saved {n} events to {args.record}. Open it in any browser.")
        else:
            dashboard.serve(args.tenant, args.port, demo=args.demo, speed=args.speed)
        return

    if args.cmd == "simulate":
        names = args.scenarios or list(sim.SCENARIOS)
        bad = [n for n in names if n not in sim.SCENARIOS]
        if bad:
            sys.exit(f"Unknown scenario(s) {bad}. Options: {', '.join(sim.SCENARIOS)}")
        print(sim.run(names, args.tenant, use_llm=args.llm, report=not args.no_report))
        return

    if args.cmd == "roy":
        if args.action == "start":
            answers = yaml.safe_load(open(args.answers)) if args.answers else None
            a = roy.interview(answers)
            tenant, policy, roster, notes = roy.build(a)
            path = roy.write(tenant, policy, roster)
            print(f"\nRoy: settings drafted for '{policy['tenant']['team_name']}' at {path}")
            print(f"Roy: {len(roster['agents'])} agents in roster, mode = shadow, status = draft.")
            for n in notes:
                print(f"Roy: note: {n}")
            print(f"Roy: {roy.DISCLAIMER}")
            print(f"\nNext:\n  roi --tenant {tenant} roy approve --by \"Your Name\"\n  roi --tenant {tenant} vault set FUB_API_KEY"
                  f"\n  roi --tenant {tenant} fub whoami\n  roi --tenant {tenant} simulate")
        elif args.action == "mls":
            print("Roy: the MLS feed. ROI uses a licensed data feed the MLS issues to the brokerage, never an agent's login.\n")
            vals = {}
            for key, q, default in roy.MLS_FIELDS:
                vals[key] = input(f"{q} [{default}] ").strip() or default
            try:
                mls = roy.set_mls(args.tenant, vals)
            except ValueError as e:
                sys.exit(f"Roy: {e}")
            print(f"Roy: MLS settings saved (status {mls['status']}).")
            if mls["status"] == "approved":
                key = mls.get("vault_key") or "MLS_FEED_TOKEN"
                tok = getpass.getpass(f"Paste the feed token to store it encrypted as {key} (hidden, blank to skip): ")
                if tok.strip():
                    Vault(args.tenant).set(key, tok.strip())
                    print(f"Roy: token stored in the Vault as {key}.")
                print(f"Next: roi --tenant {args.tenant} census research   (tests the feed with one read and turns Scout on)")
        elif args.action == "approve":
            if not args.by:
                sys.exit("Use --by \"Your Name\" so the approval is on record.")
            roy.approve(args.tenant, args.by)
            print(f"Approved by {args.by}. Mode stays shadow until you change tenant.mode yourself.")
        else:
            print(roy.status(args.tenant))
        return

    if args.cmd == "vault":
        vault = Vault(args.tenant)
        if args.action == "set":
            if not args.name:
                sys.exit("roi vault set NAME")
            val = getpass.getpass(f"Value for {args.name} (hidden): ")
            vault.set(args.name, val)
            print(f"Stored {args.name} (encrypted).")
        elif args.action == "list":
            print("\n".join(vault.names()) or "(empty)")
        elif args.action == "revoke":
            print("Revoked." if vault.revoke(args.name) else "Not found.")
        else:
            for e in vault.access_log():
                print(e)
        return

    if args.cmd in ("crm", "fub"):
        ctx = _ctx(args.tenant, with_crm=True)
        if args.action == "whoami":
            print(json.dumps(ctx.crm.whoami(), indent=2))
            return
        from .agents.atlas import roster_by_crm_user
        from .crm import to_contact
        people = ctx.crm.people(limit=args.limit)
        users = ctx.crm.users()
        by_user = roster_by_crm_user(ctx.policy)
        for p in people:
            maestro.emit(ctx, "fub.person", None, {"contact": to_contact(p, by_user)})
        print(f"Queued {len(people)} {ctx.crm.provider} people. Run `roi run --once` to process them in shadow mode.")
        if not by_user:
            print("Tip: add crm_user_id to each person in roster.yaml so ROI knows who owns each lead.")
            print("CRM users:", ", ".join(f"{u['name']}={u['id']}" for u in users))
        return

    if args.cmd == "cma":
        from .agents import cma
        ctx = _ctx(args.tenant)
        who = {"id": "cli", "email": args.email_me, "name": ctx.policy.get("tenant.team_name"), "branding": {}}
        rid = cma.request(ctx, args.address, who, radius_miles=args.radius, email_me=bool(args.email_me),
                          client_emails=args.to)
        maestro.process(ctx)
        r = cma.get(ctx, rid)
        print(r["summary"] or r["status"])
        if args.out and r.get("pdf"):
            open(args.out, "wb").write(bytes(r["pdf"]))
            print(f"Saved: {args.out}")
        return

    if args.cmd == "doctor":
        from . import doctor
        try:
            ctx = _ctx(args.tenant)
        except Exception as e:   # the database itself is the first thing to get right on a new server
            print(f"[FAIL] database: can't connect ({type(e).__name__}). Check ROI_DATABASE_URL: host, port, password, "
                  f"and that the server allows this machine.")
            sys.exit(1)
        try:
            from .crm import connect
            ctx.crm = connect(ctx.policy, ctx.vault)
        except Exception:
            ctx.crm = None
        rows = doctor.check(ctx)
        print(doctor.render(rows))
        sys.exit(1 if any(r[0] == "FAIL" for r in rows) else 0)

    if args.cmd in ("plan", "ledger", "monitor", "coach", "experiments", "versions"):
        from .agents import oversight, orchestrator
        from . import versions as V
        ctx = _ctx(args.tenant)
        if args.cmd == "plan":
            orchestrator.plan(ctx, force=args.force)
            print(ctx.db.one("SELECT summary FROM day_plans WHERE organization_id=? ORDER BY created_at DESC LIMIT 1",
                             (ctx.db.tenant,))["summary"])
        elif args.cmd == "ledger":
            print((oversight.ledger_weekly(ctx) if args.weekly else oversight.ledger_daily(ctx))["text"])
        elif args.cmd == "monitor":
            out = oversight.monitor_daily(ctx)
            print("\n".join(f"- {f['agent']}: {f['change']} ({f['evidence']})" for f in out["flags"]) or "No flags.")
            for v in out["verdicts"]:
                print(f"{v['experiment_id']}: {v['verdict']}")
        elif args.cmd == "coach":
            print(oversight.coach_morning(ctx)["text"])
        elif args.cmd == "experiments":
            if args.action == "list":
                for e in ctx.db.q("SELECT id, status, autonomy, hypothesis FROM experiments ORDER BY created_at DESC"):
                    print(f"{e['id']}  {e['status']:<11} {e['autonomy']:<11} {e['hypothesis']}")
            else:
                if not args.id or not args.by:
                    sys.exit("roi experiments " + args.action + " ID --by \"Your Name\"")
                print(oversight.approve_experiment(ctx, args.id, args.by, args.action))
        else:
            if args.action == "seed":
                print(f"Seeded {V.seed(ctx)} version(s).")
            elif args.action == "list":
                for v in ctx.db.q("SELECT id, status, protected, created_by FROM prompt_versions ORDER BY name, created_at"):
                    print(f"{v['id']:<40} {v['status']:<8} {'protected' if v['protected'] else '':<10} {v['created_by']}")
            else:
                if not args.id or not args.by:
                    sys.exit("roi versions activate ID --by \"Your Name\"")
                V.activate(ctx, args.id, args.by)
                print(f"{args.id} is active.")
        return

    if args.cmd == "desk":   # what the draft-only agents filed for a person
        from . import work
        ctx = _ctx(args.tenant)
        if args.action == "list":
            rows = work.find(ctx, agent=args.agent, status=args.status or "needs_review")
            for r in rows:
                print(f"{r['id']}  {r['agent']:<9} {r['kind']:<16} {r['status']:<12} {r['subject'] or ''}  {','.join(r['reason_codes'])}")
            print(f"{len(rows)} item(s)")
        else:
            if not args.id:
                sys.exit("give the item id (roi desk list)")
            if args.action == "show":
                print(json.dumps(work.get(ctx, args.id), indent=2, default=str))
            else:
                try:
                    out = work.review(ctx, args.id, args.action == "approve", args.by)
                    print(f"{out['id']}: {out['status']} by {args.by}")
                except (PermissionError, KeyError) as e:
                    sys.exit(f"Not done: {e}")
        return
    if args.cmd == "census":
        from .agents import census
        ctx = _ctx(args.tenant, with_crm=args.action in ("run", "research", "labels"))
        if args.action == "labels":
            from .agents import census_labels
            out = census_labels.run(ctx, full=not args.incremental)
            print(out["report"]["summary"])
            return
        if args.action in ("research", "routes"):
            from .agents import census_research as cr
            prof = cr.research(ctx) if args.action == "research" else cr.latest(ctx)
            print(cr.render(prof) if prof else "No CRM profile yet. Run: roi census research")
            return
        if args.action == "run":
            m = census.run(ctx, args.sample)
            text = census.render(m)
            out = tenant_dir(args.tenant) / "reports" / f"crm_map_{m['generated_at'][:10]}.md"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(text)
            print(text + f"\n\nSaved: {out}")
        elif args.action == "show":
            m = census.latest(ctx)
            print(census.render(m["data"]) if m else "No CRM map yet. Run: roi census run")
        else:
            if not args.by:
                sys.exit("--by NAME required (who approved it is recorded)")
            done = census.approve(ctx, args.by, args.campaign, args.all)
            print("Approved for Sofia: " + ", ".join(done))
        return

    if args.cmd == "outreach":
        from . import outreach
        ctx = _ctx(args.tenant, with_crm=args.action != "report")
        if args.action == "lists":
            for l in ctx.crm.lists():
                print(f"{l['id']:>8}  {l['name']}")
        elif args.action == "run":
            if not args.campaign:
                sys.exit("--campaign NAME required. Campaigns: " + ", ".join(c["name"] for c in outreach.campaigns(ctx)))
            run = outreach.run_campaign(ctx, args.campaign, limit=args.limit)
            _print_log(ctx)
            print("\n" + run["summary"])
        else:
            r = outreach.report(ctx)
            print(r["summary"])
            for d in r["drafts"][:20]:
                print(f"  needs consent: {d['name']}  {d.get('link') or ''}\n    draft: {d['text']}")
        return

    if args.cmd == "work":
        dsn = os.environ.get("ROI_DATABASE_URL")
        if not dsn or not dsn.startswith(("postgres://", "postgresql://")):
            sys.exit("roi work needs ROI_DATABASE_URL set to the Postgres connection string.")
        from .queue import run_pool
        print(f"ROI worker pool: {args.workers} workers, timers every {args.tick:g}s. Ctrl+C to stop.")
        run_pool(dsn, workers=args.workers, tick_seconds=args.tick)
        return

    if args.cmd == "run":
        if roy.status(args.tenant) not in ("approved",):
            sys.exit("Settings are not approved yet. Run `roi roy approve --by NAME` first.")
        ctx = _ctx(args.tenant, with_crm=bool(Vault(args.tenant).get("FUB_API_KEY", "atlas")))
        texting_live = (ctx.policy.mode != "shadow" and "client_message" in (ctx.policy.get("courier.live_capabilities") or [])
                        and ctx.policy.get("courier.client_message_provider") == "fub_ui")
        if texting_live:
            from .fub_ui import FubUISender
            ctx.sender = FubUISender(ctx.policy)
        print(f"ROI running for {args.tenant} in {ctx.policy.mode} mode"
              f"{' with FUB texting ON (safe list only until mode=live)' if texting_live else ''}. Ctrl+C to stop.")
        from . import outreach
        from .agents import atlas, courier
        while True:
            mark = len(ctx.log)
            if ctx.crm:
                from .agents import census
                census.tick(ctx)
                atlas.watch_handoffs(ctx)
                atlas.poll_replies(ctx)
            maestro.tick(ctx)
            outreach.tick(ctx)
            insight.tick(ctx)
            maestro.process(ctx)
            courier.drain(ctx)
            _print_log(ctx, mark)
            if args.once:
                break
            time.sleep(args.interval)
        return

    ctx = _ctx(args.tenant)
    if args.cmd == "report":
        print(insight.render(insight.report(ctx)))
    elif args.cmd == "trace":
        for r in ctx.db.q("SELECT at, actor, action, detail FROM audit WHERE contact_id=? ORDER BY id", (args.contact_id,)):
            print(r["at"], r["actor"], r["action"], r["detail"])
    elif args.cmd == "queue":
        for r in ctx.db.q("SELECT id, agent, capability, reason_codes, payload FROM proposals WHERE status='review' ORDER BY created_at"):
            print(r["id"], r["agent"], r["capability"], r["reason_codes"], json.loads(r["payload"]).get("text", "")[:120])
    elif args.cmd == "accept":
        h = ctx.db.one("SELECT contact_id FROM handoffs WHERE id=?", (args.handoff_id,))
        maestro.emit(ctx, "agent.accept", h and h["contact_id"], {"handoff_id": args.handoff_id, "agent": args.agent})
        maestro.process(ctx)
        _print_log(ctx)
    elif args.cmd == "kill":
        ctx.db.set_switch(ctx.now, args.level, args.key, args.state == "on", all_teams=args.all_teams)
        scope = "every team" if args.all_teams else ctx.db.tenant
        print(f"Kill switch {args.level}:{args.key} is {args.state.upper()} for {scope}.")


def run_cli():
    from .crm import CRMError
    from .fub import FUBError
    try:
        main()
    except (FUBError, CRMError, VaultError, ValueError, RuntimeError) as e:
        sys.exit(f"roi: {e}")
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    run_cli()
