"""call_model(): the one door every AI call goes through (docs/system/02-model-routing.md).

It reads the tier for the agent from config, escalates ONE call (never the whole agent) when a listed trigger fires,
applies the guardrails, and writes one agent_calls row per call, success or not:

  tiers        T1 Fable · T1_fallback Opus · T2 Sonnet · T3 Haiku            (config/routing.yaml)
  escalation   T2 -> T1 on HIGH_VALUE, HOT_REPLY, SENSITIVE, LOW_CONFIDENCE, QA_FAIL, MULTI_STEP_PLAN, MANUAL
               T3 -> T2 on LOW_CONFIDENCE, AMBIGUOUS, FREEFORM_NEEDED; never for bulk/logging tasks
  guardrails   Fable daily cap per team (Orchestrator -> Opus, everyone else -> Sonnet), outage fallback,
               runaway detector, per-agent daily cap, and the team's daily budget (roi/llm.py Meter)

Models are never hardcoded in agent code. Returns None when no model is available or a guardrail says no, so every
agent keeps a deterministic path.
"""
from __future__ import annotations

import json
import time
from datetime import timedelta
from zoneinfo import ZoneInfo

from .util import dumps, iso

LEGACY_TIER = {"small": "T3", "mid": "T2", "large": "T1"}
UP = {"T3": "T2", "T2": "T1"}


def _r(ctx, key, default=None):
    return ctx.policy.get(f"routing.{key}", default)


def agent_cfg(ctx, agent: str) -> dict:
    return ctx.policy.get(f"agents.{agent}") or {}


def default_tier(ctx, agent: str) -> str:
    return agent_cfg(ctx, agent).get("model_default") or (_r(ctx, "defaults") or {}).get(agent) or "T2"


def provider_for(ctx, agent: str, task_type: str | None) -> tuple[str, str | None]:
    """(provider, explicit model or None) for this call. A task route wins over the agent's config. Anything that
    handles lead or CRM data stays on the default provider unless routing.lead_data_providers lists the other one:
    sending client data to another AI company is a decision for the broker, not a config typo."""
    default = _r(ctx, "default_provider", "anthropic")
    route = (_r(ctx, "task_routes") or {}).get(task_type or "") or {}
    cfg = agent_cfg(ctx, agent)
    prov = route.get("provider") or cfg.get("provider") or default
    model = route.get("model") or (cfg.get("model") if cfg.get("provider") else None)
    if prov != default:
        if prov not in (_r(ctx, "providers") or {}):
            _alert(ctx, "UNKNOWN_PROVIDER", agent=agent, provider=prov)
            return default, None
        if agent in (_r(ctx, "lead_data_agents") or []) and prov not in (_r(ctx, "lead_data_providers") or [default]):
            _alert(ctx, "PROVIDER_BLOCKED_LEAD_DATA", agent=agent, provider=prov)
            return default, None
    return prov, (model if prov != default else None)


def _openai_compatible(base_url: str, key: str, body: dict) -> dict:
    """POST {base}/chat/completions (xAI, Meta Model API and others speak this format). Returns our usual shape."""
    import urllib.request
    req = urllib.request.Request(base_url.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        d = json.loads(r.read())
    u = d.get("usage") or {}
    cached = ((u.get("prompt_tokens_details") or {}).get("cached_tokens")) or 0
    return {"model": d.get("model") or body["model"],
            "content": [{"type": "text", "text": ((d.get("choices") or [{}])[0].get("message") or {}).get("content") or ""}],
            "usage": {"input_tokens": max(0, int(u.get("prompt_tokens") or 0) - cached), "cache_read_input_tokens": cached,
                      "output_tokens": int(u.get("completion_tokens") or 0)}}


def _other_provider(ctx, prov: str, model: str | None, system: str, user: str, max_tokens: int):
    """(transport callable, model) for a non-default provider, or (None, reason)."""
    spec = (_r(ctx, "providers") or {}).get(prov) or {}
    model = model or spec.get("default_model")
    if not model:
        return None, "no model set"
    fake = (getattr(ctx, "provider_transports", None) or {}).get(prov)
    if fake:
        return (lambda body: fake(body)), model
    try:
        key = ctx.vault.get(spec.get("vault_key"), "router") if ctx.vault else None
    except Exception:
        key = None
    if not key:
        return None, f"no {spec.get('vault_key')} in the Vault"
    return (lambda body: _openai_compatible(spec["base_url"], key, body)), model


def model_for(ctx, tier: str) -> str:
    tiers = _r(ctx, "tiers") or {}
    return tiers.get(tier) or tiers.get("T2") or "claude-sonnet-5-5"


def _day_start(ctx):
    tz = ZoneInfo(ctx.policy.tz)
    local = ctx.now.astimezone(tz)
    return local.replace(hour=0, minute=0, second=0, microsecond=0)


def _spent(ctx, where: str = "", args: tuple = ()) -> float:
    r = ctx.db.one(f"SELECT COALESCE(SUM(cost_usd),0) AS s FROM agent_calls WHERE organization_id=? AND created_at>=? {where}",
                   (ctx.db.tenant, iso(_day_start(ctx)), *args))
    return float(r["s"] or 0)


def escalate(ctx, agent: str, tier: str, triggers: list[str], task_type: str | None) -> tuple[str, str | None]:
    """The tier this one call runs on, and the reason code if it was escalated."""
    if not triggers or task_type in (_r(ctx, "escalation.never_escalate_tasks") or []):
        return tier, None
    allowed = _r(ctx, "escalation.T2_to_T1" if tier == "T2" else "escalation.T3_to_T2" if tier == "T3" else "x") or []
    mine = agent_cfg(ctx, agent).get("escalation_triggers")
    for t in triggers:
        if t in allowed and (mine is None or t in mine) and tier in UP:
            target = agent_cfg(ctx, agent).get("model_escalation") or UP[tier]
            return (target if target != tier else UP[tier]), t
    return tier, None


def guard(ctx, agent: str, tier: str, urgent: bool) -> tuple[str | None, str | None]:
    """Apply the guardrails. Returns (tier to use or None to refuse, status/reason)."""
    g = lambda k, d=None: _r(ctx, f"guardrails.{k}", d)
    # runaway: too many calls from one agent in the last minute
    n = ctx.db.one("SELECT COUNT(*) AS n FROM agent_calls WHERE organization_id=? AND agent=? AND created_at>=?",
                   (ctx.db.tenant, agent, iso(ctx.now - timedelta(minutes=1))))["n"]
    if n >= int(g("runaway_calls_per_min", 60)):
        _alert(ctx, "RUNAWAY_AGENT", agent=agent, calls_last_min=n)
        return None, "blocked_runaway"
    # per-agent daily cap (urgent work still goes)
    cap = (agent_cfg(ctx, agent).get("budgets") or {}).get("daily_usd")
    if cap is not None and not urgent and _spent(ctx, "AND agent=?", (agent,)) >= float(cap):
        _alert(ctx, "AGENT_DAILY_CAP", agent=agent, cap_usd=cap)
        return None, "blocked_agent_cap"
    if tier in ("T1", "T1_fallback"):
        # outage fallback: N T1 failures in a row inside the window -> Opus for a while
        o = g("outage_fallback") or {}
        recent = ctx.db.q("SELECT success FROM agent_calls WHERE organization_id=? AND tier='T1' AND created_at>=? "
                          "ORDER BY id DESC LIMIT ?", (ctx.db.tenant, iso(ctx.now - timedelta(minutes=int(o.get("minutes", 30)))),
                                                       int(o.get("consecutive_errors", 3))))
        if tier == "T1" and len(recent) >= int(o.get("consecutive_errors", 3)) and not any(r["success"] for r in recent):
            _alert(ctx, "FABLE_OUTAGE_FALLBACK")
            tier = "T1_fallback"
        # Fable daily cap per team (and per agent, when the agent sets one)
        fable = model_for(ctx, "T1")
        team_cap = g("fable_daily_usd_per_team")
        agent_fable_cap = (agent_cfg(ctx, agent).get("budgets") or {}).get("fable_daily_usd")
        over = (team_cap is not None and _spent(ctx, "AND model=?", (fable,)) >= float(team_cap)) or \
               (agent_fable_cap is not None and _spent(ctx, "AND model=? AND agent=?", (fable, agent)) >= float(agent_fable_cap))
        if tier == "T1" and over:
            _alert(ctx, "FABLE_CAP_FALLBACK", agent=agent)
            tier = "T1_fallback" if agent == "orchestrator" else "T2"
    return tier, None


def _alert(ctx, action: str, **kw):
    """One audit line per kind per hour, so a loop can't flood the log."""
    r = ctx.db.one("SELECT at FROM audit WHERE organization_id=? AND action=? ORDER BY id DESC LIMIT 1",
                   (ctx.db.tenant, action))
    from .util import parse
    if r and parse(r["at"]) > ctx.now - timedelta(hours=1):
        return
    ctx.db.audit(ctx.now, "routing", action, **kw)


def log_call(ctx, agent, task_type, tier, model, *, escalated=False, reason=None, usage=None, cost=0.0,
             latency_ms=None, success=None, status="ok", lead_id=None, prompt_version=None, experiment_id=None,
             variant_id=None, skill_versions=None) -> int:
    u = usage or {}
    ctx.db.x("INSERT INTO agent_calls(organization_id,created_at,agent,task_type,prompt_version,skill_versions,experiment_id,"
             "variant_id,model,tier,escalated,escalation_reason,input_tokens,cached_tokens,output_tokens,cost_usd,latency_ms,"
             "success,status,lead_id) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
             (ctx.db.tenant, iso(ctx.now), agent, task_type, prompt_version, dumps(skill_versions or []), experiment_id,
              variant_id, model, tier, bool(escalated), reason, int(u.get("input_tokens") or 0),
              int(u.get("cache_read_input_tokens") or 0), int(u.get("output_tokens") or 0), round(cost, 6), latency_ms,
              success, status, lead_id))
    r = ctx.db.one("SELECT MAX(id) AS id FROM agent_calls WHERE organization_id=?", (ctx.db.tenant,))
    return r["id"]


def call_model(ctx, agent: str, system: str, user: str, *, task_type: str | None = None, tier: str | None = None,
               triggers: list[str] | None = None, max_tokens: int = 600, urgent: bool = False, lead_id: str | None = None,
               want_json: bool = False, experiment_id: str | None = None, variant_id: str | None = None):
    """One AI call. Returns text (or a dict with want_json), or None to use the deterministic path."""
    llm = ctx.llm
    base = tier or default_tier(ctx, agent)
    use, reason = escalate(ctx, agent, base, triggers or [], task_type)
    pv = agent_cfg(ctx, agent).get("active_prompt_version")
    prov, pmodel = provider_for(ctx, agent, task_type)
    default_prov = _r(ctx, "default_provider", "anthropic")
    other = None
    if prov != default_prov and not reason:   # an escalated call always goes to the default provider's higher tier
        other, pmodel = _other_provider(ctx, prov, pmodel, system, user, max_tokens)
        if other is None:
            _alert(ctx, "PROVIDER_UNAVAILABLE", agent=agent, provider=prov, why=pmodel)
            prov = default_prov
    else:
        prov = default_prov
    if other is None and (llm is None or not getattr(llm, "available", False)):
        return None
    use, blocked = guard(ctx, agent, use, urgent)
    if use is None:
        log_call(ctx, agent, task_type, base, None, status=blocked, success=False, lead_id=lead_id, prompt_version=pv)
        return None
    meter = getattr(llm, "meter", None)
    if meter and not meter.allow(agent, use, urgent):
        log_call(ctx, agent, task_type, use, None, status="blocked_budget", success=False, lead_id=lead_id, prompt_version=pv)
        return None
    if want_json:
        system = system + "\nReturn only valid JSON, no prose."
    if other:
        model, use = pmodel, prov          # agent_calls.tier records the provider for non-default calls
        body = {"model": model, "max_tokens": max_tokens,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        send = other
    else:
        model = model_for(ctx, use)
        body = {"model": model, "max_tokens": max_tokens,
                "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
                "messages": [{"role": "user", "content": user}]}
        send = lambda b: llm._transport(llm.api_key, b)
    tries = 1 + int(_r(ctx, "escalation.max_retries_per_call", 1))
    data, t0 = None, time.monotonic()
    for _ in range(tries):
        try:
            data = send(body)
            break
        except Exception:
            data = None
    ms = int((time.monotonic() - t0) * 1000)
    if data is None:
        log_call(ctx, agent, task_type, use, model, escalated=bool(reason), reason=reason, latency_ms=ms,
                 success=False, status="failed", lead_id=lead_id, prompt_version=pv, experiment_id=experiment_id,
                 variant_id=variant_id)
        if meter:
            meter.record(agent, use, model, {}, urgent, "failed")
        return None
    if llm is not None:
        llm.calls += 1
    usage = data.get("usage") or {}
    from .llm import price_call
    prices = _r(ctx, "pricing") or ctx.policy.get("model_routing.prices_usd_per_mtok", {}) or {}
    cost = price_call(prices, data.get("model") or model, usage)
    log_call(ctx, agent, task_type, use, data.get("model") or model, escalated=bool(reason), reason=reason, usage=usage,
             cost=cost, latency_ms=ms, success=True, status="ok", lead_id=lead_id, prompt_version=pv,
             experiment_id=experiment_id, variant_id=variant_id)
    if meter:
        meter.record(agent, use, data.get("model") or model, usage, urgent, "ok")
    text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
    if not want_json:
        return text
    t = text.strip().strip("`")
    try:
        return json.loads(t[t.find("{"): t.rfind("}") + 1])
    except Exception:
        return None
