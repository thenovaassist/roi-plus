"""Roy, the Architect (ROI HQ).

Roy is the first conversation every new team has with ROI: "Tell me about your team."
He writes the team's SETTINGS (policy overrides + roster), never the code. One codebase
serves every team; Roy tailors the config. A human approves before anything runs.
"""
from __future__ import annotations

from datetime import datetime, timezone

import yaml

from .config import tenant_dir
from .util import slug

DISCLAIMER = ("Contact hours, consent and disclosure settings are conservative defaults, not legal advice. "
              "Your broker or an attorney must confirm them before any live client channel.")

QUESTIONS = [
    ("team_name", "What's your team called?", "The Lightbourn Group"),
    ("city", "Which city is your main market?", "El Paso"),
    ("state", "State or province?", "TX"),
    ("country", "Country (2-letter code)?", "US"),
    ("timezone", "Time zone (IANA name)?", "America/Denver"),
    ("crm", "Which CRM? (v0.1 supports: fub)", "fub"),
    ("price_low", "Typical price band, low end (number)?", "300000"),
    ("price_high", "Typical price band, high end (number)?", "700000"),
    ("median_price", "Median sale price in your market, if you know it (blank to skip)?", ""),
    ("languages", "Languages your clients use (comma separated: en,es)?", "en,es"),
    ("team_lead", "Team lead's name?", "Isacc Lightbourn"),
    ("lead_hosts_consults", "Does the team lead host buyer consultations? (y/n)", "y"),
    ("escalation", "Who gets escalations when no agent claims a hot lead? (comma separated names)", "Isaiah Aranda, Isacc Lightbourn"),
    ("hot_minutes", "Max minutes to answer a HOT lead?", "5"),
    ("warm_minutes", "Max minutes to answer a WARM lead?", "15"),
    ("daily_conversations", "Team standard: minimum conversations per agent per day?", "5"),
    ("keep_contact_hours", "Keep the default contact hours (Mon-Sat 9-8, Sun 12-8, replies 8-9)? (y/n)", "y"),
    # The MLS: a licensed feed issued to the brokerage, never an agent's login. The token goes in the Vault later.
    ("mls_name", "Which MLS does the team belong to? (blank to skip)", ""),
    ("mls_status", "MLS data feed status? (not_requested / requested / approved)", "not_requested"),
]

MLS_FIELDS = [
    ("provider", "Data vendor that delivers the feed (e.g. bridge, trestle, spark, mls_direct)", ""),
    ("feed_type", "License type (broker_back_office / idx / vow)", "broker_back_office"),
    ("base_url", "RESO Web API root URL from the vendor (blank if not issued yet)", ""),
    ("status", "Status (not_requested / requested / approved)", "requested"),
    ("approved_uses", "Approved uses, comma separated (buyer_matching, cma, agent_search)", "buyer_matching,cma,agent_search"),
    ("cache", "Does the license allow ROI to keep a copy for search? (y/n)", "n"),
]
MLS_STATUSES = {"not_requested", "requested", "approved"}


def mls_settings(values: dict) -> dict:
    """Clean MLS answers into integrations.mls (no secrets: the token is stored separately in the Vault)."""
    status = str(values.get("status") or "not_requested").strip().lower()
    if status not in MLS_STATUSES:
        raise ValueError(f"MLS status must be one of {sorted(MLS_STATUSES)}")
    out = {"status": status}
    for k in ("name", "provider", "feed_type", "base_url"):
        v = str(values.get(k) or "").strip()
        if v:
            out[k] = v
    if out.get("base_url") and not out["base_url"].startswith("https://"):
        raise ValueError("The feed URL must start with https://")
    uses = values.get("approved_uses")
    if uses:
        out["approved_uses"] = [u.strip() for u in (uses.split(",") if isinstance(uses, str) else uses) if u.strip()]
    if "cache" in values:
        out["cache"] = str(values["cache"]).lower().startswith("y") or values["cache"] is True
    return out


def set_mls(tenant: str, values: dict) -> dict:
    """Update a team's MLS settings in its policy (Roy's file). Returns the new integrations.mls."""
    f = tenant_dir(tenant) / "policy.yaml"
    data = yaml.safe_load(f.read_text()) if f.exists() else {}
    cur = ((data.get("integrations") or {}).get("mls") or {})
    cur.update(mls_settings({**cur, **values}))
    data.setdefault("integrations", {})["mls"] = cur
    header = f.read_text().split("\n", 1)[0] if f.exists() else "# Written by Roy."
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(header + "\n" + yaml.safe_dump(data, sort_keys=False, allow_unicode=True))
    return cur


def interview(answers: dict | None = None, ask=input) -> dict:
    a = dict(answers or {})
    if answers is None:
        print("\nRoy here, the Architect. I set ROI up for your team. Tell me about your team.\n")
    for key, q, default in QUESTIONS:
        if key in a:
            continue
        if answers is not None:
            a[key] = default
            continue
        v = ask(f"{q} [{default}] ").strip()
        a[key] = v or default
    if "agents" not in a:
        if answers is not None:
            a["agents"] = []
        else:
            n = int(ask("How many agents should be in lead rotation? [0] ").strip() or 0)
            a["agents"] = []
            for i in range(n):
                name = ask(f"  Agent {i + 1} name: ").strip()
                es = ask("    Speaks Spanish with clients? (y/n) [n] ").strip().lower().startswith("y")
                on = ask("    In hot-lead rotation now? (y/n) [y] ").strip().lower() != "n"
                a["agents"].append({"name": name, "spanish": es, "lead_on": on})
    return a


def build(a: dict) -> tuple[str, dict, dict, list[str]]:
    tenant = a.get("organization_id") or slug(a["team_name"])
    yn = lambda v: str(v).lower().startswith("y") or v is True
    notes = []
    policy = {
        "tenant": {"id": tenant, "team_name": a["team_name"], "timezone": a["timezone"], "mode": "shadow",
                   "market": f"{a['city']}, {a['state']}, {a['country']}"},
        "market": {"price_band": [int(a["price_low"]), int(a["price_high"])],
                   "median_price": int(a["median_price"]) if str(a.get("median_price", "")).strip() else None,
                   "client_languages": [x.strip() for x in str(a["languages"]).split(",") if x.strip()],
                   "research_source": "manual (Surveyor not built yet)"},
        "client_care": {"first_response_minutes": {"hot": int(a["hot_minutes"]), "warm": int(a["warm_minutes"])}},
        "team_standards": {"daily_conversations_min": int(a["daily_conversations"])},
        "crm": {"provider": a["crm"]},
        "roy": {"status": "draft", "built_at": datetime.now(timezone.utc).isoformat(), "disclaimer": DISCLAIMER},
        "integrations": {"mls": mls_settings({"name": a.get("mls_name"), "status": a.get("mls_status")})},
    }
    esc_ids = [slug(n).split("-")[0] for n in str(a["escalation"]).split(",") if n.strip()]
    policy["baton"] = {"escalation_contacts": esc_ids}
    if not yn(a["keep_contact_hours"]):
        notes.append("You chose custom contact hours: edit contact_hours in policy.yaml, then have your broker confirm.")
    if a["country"].upper() != "US":
        notes.append(f"No Guardian policy pack exists for {a['country']} yet. Contact, consent and privacy rules must be "
                     "set with a local broker or attorney before any live channel.")
        policy["contact_hours"] = {"status": "REQUIRED_DECISION_NON_US"}
    if a["crm"].lower() != "fub":
        notes.append(f"CRM '{a['crm']}' has no adapter in v0.1. ROI can run the simulator, not a live sync.")
    lead_id = slug(a["team_lead"]).split("-")[0]
    roster = {
        "team_leads": [{"id": lead_id, "name": a["team_lead"], "role": "team_lead",
                        "hosts_buyer_consults": yn(a["lead_hosts_consults"])}]
                      + [{"id": e, "name": n.strip(), "role": "escalation"}
                         for e, n in zip(esc_ids, str(a["escalation"]).split(",")) if e != lead_id],
        "agents": [{"id": slug(ag["name"]).split("-")[0], "name": ag["name"],
                    "languages": ["en", "es"] if ag.get("spanish") else ["en"],
                    "lead_on": bool(ag.get("lead_on", True))} for ag in a.get("agents", [])],
    }
    if policy["integrations"]["mls"]["status"] != "approved":
        notes.append("No approved MLS feed yet: Scout and Jarvis's MLS search stay off. Request a licensed RESO Web API "
                     "feed for the brokerage, then run `roi roy mls`. Never use an agent's MLS login.")
    if not roster["agents"]:
        notes.append("No agents in rotation yet. Add them to roster.yaml before Baton can hand off.")
    return tenant, policy, roster, notes


def write(tenant: str, policy: dict, roster: dict) -> str:
    d = tenant_dir(tenant)
    d.mkdir(parents=True, exist_ok=True)
    header = "# Written by Roy (ROI HQ Architect). Overrides only; everything else comes from config/policy.defaults.yaml.\n"
    (d / "policy.yaml").write_text(header + yaml.safe_dump(policy, sort_keys=False, allow_unicode=True))
    (d / "roster.yaml").write_text("# Written by Roy. Isacc/team lead controls lead_on.\n" +
                                   yaml.safe_dump(roster, sort_keys=False, allow_unicode=True))
    return str(d)


def approve(tenant: str, who: str):
    f = tenant_dir(tenant) / "policy.yaml"
    data = yaml.safe_load(f.read_text())
    data.setdefault("roy", {}).update({"status": "approved", "approved_by": who,
                                       "approved_at": datetime.now(timezone.utc).isoformat()})
    f.write_text(f.read_text().split("\n", 1)[0] + "\n" + yaml.safe_dump(data, sort_keys=False, allow_unicode=True))


def status(tenant: str) -> str:
    f = tenant_dir(tenant) / "policy.yaml"
    if not f.exists():
        return "missing"
    return (yaml.safe_load(f.read_text()) or {}).get("roy", {}).get("status", "unknown")
