"""roi doctor: the preflight for a server. Checks everything a team needs before `roi work` can run its day,
and says what each agent will do about what's missing. Reads only; never prints a secret."""
from __future__ import annotations

import os

from .config import config_dir
from .util import parse

TABLES = ["contacts", "events", "proposals", "outbox", "audit", "crm_map", "crm_profile", "mls_listings", "cma_reports",
          "agent_calls", "consent", "suppression", "compliance_decisions", "prompt_versions", "experiments",
          "census_labels", "outreach_list", "day_plans", "number_health", "usage"]


def check(ctx, with_crm: bool = True) -> list[tuple[str, str, str]]:
    """Returns (level, name, detail) rows. level: PASS | WARN | FAIL."""
    p, out = ctx.policy, []
    add = lambda lvl, name, detail="": out.append((lvl, name, detail))
    pg = bool(os.environ.get("ROI_DATABASE_URL"))
    add("PASS" if pg else "WARN", "database", "Postgres (ROI_DATABASE_URL)" if pg else "local SQLite file: fine for testing, `roi work` needs Postgres")
    missing = []
    for t in TABLES:
        try:
            ctx.db.one(f"SELECT 1 AS x FROM {t} LIMIT 1")
        except Exception:
            missing.append(t)
            try:
                ctx.db.conn.rollback()
            except Exception:
                pass
    add("FAIL" if missing else "PASS", "tables", ("missing: " + ", ".join(missing) + " -> apply supabase/migrations") if missing else f"{len(TABLES)} present")
    if pg and not missing:
        try:
            ok = ctx.db.one("SELECT 1 AS x FROM public.organizations WHERE slug=?", (ctx.db.tenant,))
            add("PASS" if ok else "FAIL", "team row", "" if ok else f"no public.organizations row with slug {ctx.db.tenant!r}")
        except Exception as e:
            add("FAIL", "team row", str(e)[:120])
    add("PASS" if p.get("routing.tiers.T1") else "FAIL", "model routing", "config/routing.yaml loaded" if p.get("routing.tiers.T1") else "config/routing.yaml not found (ROI_CONFIG_DIR)")
    for name in ("conversation_brain.md", "nepq-lead-brain.md"):
        ok = (config_dir() / "brain" / name).exists()
        add("PASS" if ok else "FAIL", f"brain {name}", "" if ok else "Sofia can't draft without it")
    if not missing:
        n = ctx.db.one("SELECT COUNT(*) AS n FROM prompt_versions WHERE status='active'")["n"]
        add("PASS" if n else "WARN", "prompt versions", f"{n} active" if n else "none seeded -> roi versions seed")
    add("PASS", "mode", f"{p.mode}; live: {p.get('courier.live_capabilities') or 'nothing'}"
        + (" (shadow records every action and sends nothing)" if p.mode == "shadow" else ""))
    v = ctx.vault
    has = lambda name, who: _has(v, name, who)
    vk = bool(os.environ.get("ROI_VAULT_KEY")) or not pg
    add("PASS" if vk else "WARN", "vault key", "" if vk else "ROI_VAULT_KEY not set: stored keys cannot be read on a fresh server (env fallback still works)")
    add("PASS" if has("ANTHROPIC_API_KEY", "nova") else "WARN", "Anthropic key", "" if has("ANTHROPIC_API_KEY", "nova") else "no key: agents use rules and templates only")
    if has("FUB_API_KEY", "atlas") or p.get("crm.provider", "fub") != "fub":
        if with_crm and ctx.crm:
            try:
                me = ctx.crm.whoami()
                add("PASS", "CRM key", f"{ctx.crm.provider}: {me.get('name')} ({me.get('role')})")
            except Exception as e:
                add("FAIL", "CRM key", f"key rejected: {str(e)[:100]}")
        else:
            add("PASS", "CRM key", "stored (not tested)")
    else:
        add("WARN", "CRM key", "no FUB_API_KEY: Census, Atlas and outreach stay idle")
    tw = has("TWILIO_SID", "courier") and has("TWILIO_TOKEN", "courier")
    add("PASS" if tw else "WARN", "Twilio", "" if tw else "no keys: fine in shadow; agent alerts and texts can't go live")
    if tw and not (p.get("courier.twilio.alerts_from") and p.get("courier.twilio.clients_from")):
        add("WARN", "Twilio numbers", "set courier.twilio.alerts_from and clients_from in the team's policy")
    phones = [a["id"] for a in p.agents() if not a.get("phone")]
    add("WARN" if phones else "PASS", "roster phones", ("no phone for: " + ", ".join(phones[:8])) if phones else "")
    ids = [a["id"] for a in p.agents() if not (a.get("crm_user_id") or a.get("fub_user_id"))]
    add("WARN" if ids else "PASS", "roster CRM user ids", ("missing for: " + ", ".join(ids[:8])) if ids else "")
    add("PASS" if p.get("consent.broker_name") else "WARN", "broker name", "" if p.get("consent.broker_name") else "unset: client texts can't go live (TREC)")
    d = p.get("consent.ai_disclosure")
    add("WARN" if d in (None, "REQUIRED_DECISION") else "PASS", "AI disclosure", "broker decision pending: client texts can't go live" if d in (None, "REQUIRED_DECISION") else str(d))
    from .agents.compliance import send_route
    r = send_route(ctx)
    note = ""
    if r == "fub_automation" and not p.get("courier.fub_automation.confirmed_by"):
        note = "not confirmed in FUB yet: it will refuse to send"
    add("WARN" if note else "PASS", "send route", f"{r} {note}".strip())
    rep = p.get("insight.report_to") or []
    add("PASS" if rep else "WARN", "reports to", ", ".join(rep) if rep else "insight.report_to is empty: nobody gets the morning report")
    m = p.get("integrations.mls.status", "not_requested")
    add("PASS" if m == "approved" else "WARN", "MLS feed", f"{m}" + ("" if m == "approved" else ": Scout, MLS search and CMAs stay off"))
    add("PASS" if (p.get("courier.email.from") and has("SENDGRID_API_KEY", "courier")) else "WARN", "email",
        "" if (p.get("courier.email.from") and has("SENDGRID_API_KEY", "courier")) else "no sender or SendGrid key: CMA emails are recorded, not sent")
    if not missing:
        last = ctx.db.one("SELECT MAX(generated_at) AS t FROM crm_map WHERE organization_id=?", (ctx.db.tenant,))
        t = last and last["t"]
        add("PASS" if t else "WARN", "Census map", f"last {str(t)[:10]}" if t else "none yet: runs on its own once the CRM key works (or: roi census run)")
    return out


def _has(vault, name, who) -> bool:
    try:
        return bool(vault and (name in vault.names() or os.environ.get(name)))
    except Exception:
        return bool(os.environ.get(name))


def render(rows) -> str:
    mark = {"PASS": "ok  ", "WARN": "warn", "FAIL": "FAIL"}
    lines = [f"[{mark[l]}] {n}{': ' + d if d else ''}" for l, n, d in rows]
    f, w = sum(1 for r in rows if r[0] == "FAIL"), sum(1 for r in rows if r[0] == "WARN")
    lines.append("")
    lines.append("Ready to run." if not f and not w else f"{f} blocking, {w} warnings. Shadow mode can run with warnings; FAIL items must be fixed first." if not f else f"{f} blocking problem(s). Fix them before `roi work`.")
    return "\n".join(lines)
