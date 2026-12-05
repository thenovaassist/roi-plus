"""Model adapter. Agents never call a model provider directly; they call this.

If no ANTHROPIC_API_KEY is available (vault or env), every agent falls back to its
deterministic path, so the whole pipeline runs offline for testing.

Every call goes through the team's Meter (attached by Ctx):
  - before: today's spend for the team is checked against maestro.daily_model_budget_usd.
    Over the cap, non-urgent calls are refused (the agent uses its template instead).
    Urgent work (HOT leads, P0/P1) is never blocked.
  - after: tokens and dollar cost are written to the `usage` table. That table is the
    budget check, the cost report per agent, and the billing data per team.
"""
from __future__ import annotations

import json
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

API = "https://api.anthropic.com/v1/messages"


def price_call(prices: dict, model: str, usage: dict) -> float:
    """Dollar cost of one call from the API's usage block and the policy price table."""
    p = prices.get(model)
    if not p:
        return 0.0
    inp = int(usage.get("input_tokens") or 0)
    cw = int(usage.get("cache_creation_input_tokens") or 0)
    cr = int(usage.get("cache_read_input_tokens") or 0)
    out = int(usage.get("output_tokens") or 0)
    threshold = p.get("long_prompt_tokens")
    if threshold and (inp + cw + cr) > threshold and p.get("long"):
        p = {**p, **p["long"]}
    return (inp * p["input"] + cw * p["cache_write"] + cr * p["cache_read"] + out * p["output"]) / 1_000_000


class Meter:
    """Budget guard and usage ledger for one team."""

    def __init__(self, ctx):
        self.ctx = ctx

    def _day(self) -> str:
        return self.ctx.now.astimezone(ZoneInfo(self.ctx.policy.tz)).date().isoformat()

    def spent_today(self) -> float:
        r = self.ctx.db.one("SELECT COALESCE(SUM(cost_usd), 0) AS s FROM usage WHERE organization_id=? AND day=?",
                            (self.ctx.db.tenant, self._day()))
        return float(r["s"] or 0)

    def cap(self) -> float | None:
        v = self.ctx.policy.get("maestro.daily_model_budget_usd")
        return float(v) if v is not None else None

    def allow(self, agent: str, tier: str, urgent: bool) -> bool:
        cap = self.cap()
        if cap is None:
            return True
        spent = self.spent_today()
        p = self.ctx.policy
        alert_at = cap * float(p.get("maestro.budget_alert_pct", 80)) / 100
        if spent >= alert_at and not self._audited_today("BUDGET_ALERT"):
            self.ctx.db.audit(self.ctx.now, "maestro", "BUDGET_ALERT", spent_usd=round(spent, 4), cap_usd=cap)
            self.ctx.say("maestro", f"Model spend ${spent:.2f} reached {p.get('maestro.budget_alert_pct', 80)}% of "
                                    f"today's ${cap:.2f} budget")
        if spent < cap or urgent or not p.get("maestro.budget_hard_stop", True):
            return True
        self.record(agent, tier, None, {}, urgent, "blocked_budget")
        if not self._audited_today("BUDGET_HARD_STOP"):
            self.ctx.db.audit(self.ctx.now, "maestro", "BUDGET_HARD_STOP", spent_usd=round(spent, 4), cap_usd=cap)
            self.ctx.say("maestro", f"Daily model budget ${cap:.2f} reached; non-urgent drafting uses templates until tomorrow")
        return False

    def _audited_today(self, action: str) -> bool:
        day = self._day()
        rows = self.ctx.db.q("SELECT at FROM audit WHERE organization_id=? AND action=? ORDER BY id DESC LIMIT 1",
                             (self.ctx.db.tenant, action))
        if not rows:
            return False
        last = datetime.fromisoformat(rows[0]["at"]).astimezone(ZoneInfo(self.ctx.policy.tz)).date().isoformat()
        return last == day

    def record(self, agent, tier, model, usage: dict, urgent: bool, status: str) -> float:
        prices = self.ctx.policy.get("routing.pricing") or self.ctx.policy.get("model_routing.prices_usd_per_mtok", {}) or {}
        cost = price_call(prices, model, usage) if model and status == "ok" else 0.0
        self.ctx.db.x(
            "INSERT INTO usage(organization_id,at,day,agent,tier,model,input_tokens,output_tokens,cache_read_tokens,"
            "cache_write_tokens,cost_usd,urgent,status) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (self.ctx.db.tenant, self.ctx.now.isoformat(), self._day(), agent, tier, model,
             int(usage.get("input_tokens") or 0), int(usage.get("output_tokens") or 0),
             int(usage.get("cache_read_input_tokens") or 0), int(usage.get("cache_creation_input_tokens") or 0),
             round(cost, 6), 1 if urgent else 0, status))
        return cost


class LLM:
    def __init__(self, api_key: str | None, models: dict, budget=None, transport=None):
        self.api_key = api_key
        self.models = models  # {"small": id, "mid": id, "large": id}
        self.calls = 0
        self.meter: Meter | None = None   # attached by Ctx
        self._transport = transport or _http_post  # tests swap this for a fake API

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    def complete(self, tier: str, system: str, user: str, max_tokens: int = 600,
                 agent: str = "unknown", urgent: bool = False) -> str | None:
        if not self.available:
            return None
        if self.meter:  # every call goes through call_model(): tiers, escalation, guardrails, agent_calls log
            from .routing import LEGACY_TIER, call_model
            return call_model(self.meter.ctx, agent, system, user, task_type=agent,
                              tier=LEGACY_TIER.get(tier, tier), max_tokens=max_tokens, urgent=urgent)
        model = self.models.get(tier) or self.models["mid"]
        body = {
            "model": model,
            "max_tokens": max_tokens,
            # cache the long, unchanging instructions (doctrine, brand voice, skill)
            "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            "messages": [{"role": "user", "content": user}],
        }
        try:
            data = self._transport(self.api_key, body)
        except Exception as e:  # model failure never stops the pipeline
            print(f"[llm] call failed, using deterministic fallback: {e}")
            if self.meter:
                self.meter.record(agent, tier, model, {}, urgent, "failed")
            return None
        self.calls += 1
        if self.meter:
            self.meter.record(agent, tier, data.get("model") or model, data.get("usage") or {}, urgent, "ok")
        return "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")

    def json(self, tier: str, system: str, user: str, max_tokens: int = 800,
             agent: str = "unknown", urgent: bool = False) -> dict | None:
        txt = self.complete(tier, system + "\nReturn only valid JSON, no prose.", user, max_tokens, agent, urgent)
        if not txt:
            return None
        txt = txt.strip()
        if txt.startswith("```"):
            txt = txt.strip("`")
            txt = txt[txt.find("{"):]
        try:
            return json.loads(txt[txt.find("{"): txt.rfind("}") + 1])
        except Exception:
            return None


def _http_post(api_key: str, body: dict) -> dict:
    req = urllib.request.Request(API, data=json.dumps(body).encode(), method="POST", headers={
        "x-api-key": api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())
