"""call_model(): tiers from config, per-call escalation, guardrails, and one agent_calls row per call."""
from datetime import timedelta

from roi.llm import LLM
from roi.routing import call_model, log_call
from roi.util import iso


class API:
    def __init__(self, fail_first=0):
        self.bodies, self.fail_first = [], fail_first

    def __call__(self, key, body):
        self.bodies.append(body)
        if self.fail_first:
            self.fail_first -= 1
            raise RuntimeError("boom")
        return {"model": body["model"], "content": [{"type": "text", "text": '{"ok": true}'}],
                "usage": {"input_tokens": 1000, "output_tokens": 500}}


def setup(s, api=None):
    api = api or API()
    s.ctx.llm = LLM("k", s.ctx.policy.get("model_routing.models"), transport=api)
    s.ctx.__post_init__()
    s.ctx.policy.data["maestro"]["daily_model_budget_usd"] = 1000
    return api


def models(api):
    return [b["model"] for b in api.bodies]


def test_tier_comes_from_config_and_every_call_is_logged_and_priced(s):
    api = setup(s)
    assert call_model(s.ctx, "sofia", "sys", "hi", task_type="outreach_draft") == '{"ok": true}'
    assert call_model(s.ctx, "census", "sys", "hi", task_type="classify") is not None
    assert models(api) == ["claude-sonnet-5-5", "claude-haiku-5-5"]
    rows = s.ctx.db.q("SELECT agent, tier, model, cost_usd, success, status FROM agent_calls ORDER BY id")
    assert [(r["agent"], r["tier"]) for r in rows] == [("sofia", "T2"), ("census", "T3")]
    assert float(rows[0]["cost_usd"]) == round((1000 * 2 + 500 * 10) / 1e6, 6)
    assert all(r["status"] == "ok" for r in rows)


def test_escalation_is_per_call_and_only_on_listed_triggers(s):
    api = setup(s)
    call_model(s.ctx, "sofia", "s", "u", triggers=["HOT_REPLY"])
    call_model(s.ctx, "sofia", "s", "u")
    call_model(s.ctx, "sofia", "s", "u", triggers=["AMBIGUOUS"])          # a T3 trigger does nothing on T2
    call_model(s.ctx, "census", "s", "u", triggers=["LOW_CONFIDENCE"])   # T3 -> T2
    call_model(s.ctx, "census", "s", "u", triggers=["LOW_CONFIDENCE"], task_type="bulk_tagging")  # never escalates
    assert models(api) == ["claude-fable-5-2", "claude-sonnet-5-5", "claude-sonnet-5-5", "claude-sonnet-5-5",
                           "claude-haiku-5-5"]
    r = s.ctx.db.one("SELECT escalated, escalation_reason FROM agent_calls ORDER BY id LIMIT 1")
    assert r["escalated"] and r["escalation_reason"] == "HOT_REPLY"


def test_fable_daily_cap_falls_back_orchestrator_to_opus_and_others_to_sonnet(s):
    api = setup(s)
    log_call(s.ctx, "sofia", "x", "T1", "claude-fable-5-2", cost=5.0, success=True)
    call_model(s.ctx, "orchestrator", "s", "u")
    call_model(s.ctx, "sofia", "s", "u", triggers=["SENSITIVE"])
    assert models(api) == ["claude-opus-5-5", "claude-sonnet-5-5"]
    assert s.ctx.db.one("SELECT 1 FROM audit WHERE action='FABLE_CAP_FALLBACK'")


def test_three_fable_errors_route_t1_to_opus(s):
    api = setup(s)
    for _ in range(3):
        log_call(s.ctx, "orchestrator", "x", "T1", "claude-fable-5-2", success=False, status="failed")
    call_model(s.ctx, "orchestrator", "s", "u")
    assert models(api) == ["claude-opus-5-5"]


def test_runaway_agent_is_stopped_and_logged(s):
    setup(s)
    s.ctx.policy.data["routing"]["guardrails"]["runaway_calls_per_min"] = 3
    for _ in range(3):
        log_call(s.ctx, "sofia", "x", "T2", "claude-sonnet-5-5", success=True)
    assert call_model(s.ctx, "sofia", "s", "u") is None
    assert s.ctx.db.one("SELECT status FROM agent_calls ORDER BY id DESC LIMIT 1")["status"] == "blocked_runaway"
    assert s.ctx.db.one("SELECT 1 FROM audit WHERE action='RUNAWAY_AGENT'")


def test_per_agent_daily_cap_pauses_non_urgent_work_only(s):
    setup(s)
    s.ctx.policy.data["agents"]["sofia"]["budgets"]["daily_usd"] = 1.0
    log_call(s.ctx, "sofia", "x", "T2", "claude-sonnet-5-5", cost=1.0, success=True)
    assert call_model(s.ctx, "sofia", "s", "u") is None
    assert call_model(s.ctx, "sofia", "s", "u", urgent=True) is not None


def test_one_retry_then_logged_failure(s):
    api = setup(s, API(fail_first=1))
    assert call_model(s.ctx, "sofia", "s", "u") is not None, "one retry"
    api.fail_first = 5
    assert call_model(s.ctx, "sofia", "s", "u") is None
    last = s.ctx.db.one("SELECT success, status FROM agent_calls ORDER BY id DESC LIMIT 1")
    assert last["status"] == "failed" and not last["success"]


def test_json_mode_and_no_key_means_deterministic_path(s):
    setup(s)
    assert call_model(s.ctx, "census", "s", "u", want_json=True) == {"ok": True}
    s.ctx.llm.api_key = None
    assert call_model(s.ctx, "census", "s", "u") is None


def test_legacy_complete_goes_through_call_model(s):
    api = setup(s)
    s.ctx.llm.complete("mid", "s", "u", agent="nova")
    assert models(api) == ["claude-sonnet-5-5"]
    assert s.ctx.db.one("SELECT agent FROM agent_calls")["agent"] == "nova"


def _other(s, name="meta", model="muse-test"):
    s.ctx.policy.data["routing"]["providers"][name]["default_model"] = model
    seen = []

    def fake(body):
        seen.append(body)
        return {"model": body["model"], "content": [{"type": "text", "text": "caption"}],
                "usage": {"input_tokens": 100, "output_tokens": 50}}
    s.ctx.provider_transports = {name: fake}
    return seen


def test_an_agent_can_run_on_another_provider_from_config(s):
    api = setup(s)
    seen = _other(s)
    s.ctx.policy.data["agents"]["prism"]["provider"] = "meta"
    assert call_model(s.ctx, "prism", "sys", "plan the week") == "caption"
    assert seen[0]["model"] == "muse-test" and seen[0]["messages"][0]["role"] == "system" and api.bodies == []
    row = s.ctx.db.one("SELECT model, tier FROM agent_calls ORDER BY id DESC LIMIT 1")
    assert row["model"] == "muse-test" and row["tier"] == "meta"


def test_one_kind_of_task_can_be_routed_to_another_provider(s):
    api = setup(s)
    seen = _other(s, "xai", "grok-test")
    s.ctx.policy.data["routing"]["task_routes"] = {"trend_research": {"provider": "xai"}}
    call_model(s.ctx, "prism", "s", "u", task_type="trend_research")
    call_model(s.ctx, "prism", "s", "u", task_type="content_plan")
    assert len(seen) == 1 and models(api) == ["claude-sonnet-5-5"]


def test_lead_data_agents_stay_on_the_default_provider(s):
    api = setup(s)
    seen = _other(s, "xai", "grok-test")
    s.ctx.policy.data["agents"]["sofia"]["provider"] = "xai"
    call_model(s.ctx, "sofia", "s", "u")
    assert seen == [] and models(api) == ["claude-sonnet-5-5"]
    assert s.ctx.db.one("SELECT 1 FROM audit WHERE action='PROVIDER_BLOCKED_LEAD_DATA'")
    s.ctx.policy.data["routing"]["lead_data_providers"] = ["anthropic", "xai"]   # the broker signed off
    call_model(s.ctx, "sofia", "s", "u")
    assert len(seen) == 1


def test_missing_key_or_model_falls_back_to_claude_and_says_so(s):
    api = setup(s)
    s.ctx.policy.data["agents"]["prism"]["provider"] = "meta"      # no model id, no key
    assert call_model(s.ctx, "prism", "s", "u") is not None
    assert models(api) == ["claude-sonnet-5-5"]
    assert s.ctx.db.one("SELECT 1 FROM audit WHERE action='PROVIDER_UNAVAILABLE'")
