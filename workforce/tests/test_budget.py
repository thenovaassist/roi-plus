"""AI cost control: every model call is priced, logged per team and agent, and stopped at the daily cap."""
import pytest

from roi.llm import LLM, price_call


PRICES = {
    "claude-haiku-5-5": {"input": 0.10, "cache_write": 0.125, "cache_read": 0.01, "output": 0.50,
                         "long_prompt_tokens": 100000,
                         "long": {"input": 0.50, "cache_write": 0.625, "cache_read": 0.05, "output": 2.50}},
    "claude-sonnet-5-5": {"input": 2.0, "cache_write": 2.5, "cache_read": 0.10, "output": 10.0},
}


def test_price_call_sonnet():
    u = {"input_tokens": 1_000_000, "output_tokens": 100_000, "cache_read_input_tokens": 1_000_000}
    assert price_call(PRICES, "claude-sonnet-5-5", u) == pytest.approx(2.0 + 1.0 + 0.10)


def test_price_call_haiku_long_prompt_tier():
    short = {"input_tokens": 50_000, "output_tokens": 1_000}
    long = {"input_tokens": 60_000, "cache_read_input_tokens": 50_000, "output_tokens": 1_000}
    assert price_call(PRICES, "claude-haiku-5-5", short) == pytest.approx((50_000 * 0.10 + 1_000 * 0.50) / 1e6)
    assert price_call(PRICES, "claude-haiku-5-5", long) == pytest.approx((60_000 * 0.50 + 50_000 * 0.05 + 1_000 * 2.50) / 1e6)


def test_unknown_model_costs_zero_not_crash():
    assert price_call(PRICES, "some-other-model", {"input_tokens": 10}) == 0.0


class FakeAPI:
    """Stands in for the Anthropic API: each call 'uses' 1M input + 100k output tokens on Sonnet ($3.00)."""
    def __init__(self):
        self.calls = 0

    def __call__(self, key, body):
        self.calls += 1
        return {"model": body["model"], "content": [{"type": "text", "text": "Hi! When are you hoping to move?"}],
                "usage": {"input_tokens": 1_000_000, "output_tokens": 100_000}}


def _metered(s, cap=10):
    api = FakeAPI()
    s.ctx.llm = LLM("test-key", s.ctx.policy.get("model_routing.models"), transport=api)
    s.ctx.__post_init__()
    s.ctx.policy.data["maestro"]["daily_model_budget_usd"] = cap
    s.ctx.policy.data["agents"]["sofia"]["budgets"]["daily_usd"] = 1000  # these tests are about the team cap
    return api


def test_every_call_is_logged_with_cost_per_team_and_agent(s):
    api = _metered(s)
    assert s.ctx.llm.complete("mid", "sys", "hello", agent="sofia") is not None
    row = s.ctx.db.one("SELECT * FROM usage")
    assert row["organization_id"] == "lightbourn-group" and row["agent"] == "sofia" and row["status"] == "ok"
    assert row["model"] == "claude-sonnet-5-5" and float(row["cost_usd"]) == pytest.approx(3.0)
    assert api.calls == 1


def test_hard_stop_at_daily_cap_but_hot_leads_still_get_through(s):
    api = _metered(s, cap=10)
    results = [s.ctx.llm.complete("mid", "sys", "x", agent="sofia") for _ in range(6)]
    assert results[:4] == [results[0]] * 4 and results[0] is not None, "4 calls x $3 = $12 crosses the $10 cap"
    assert results[4] is None and results[5] is None, "non-urgent calls stop once the cap is passed"
    assert api.calls == 4
    assert s.ctx.llm.complete("mid", "sys", "x", agent="sofia", urgent=True) is not None, "HOT work is exempt"
    actions = [r["action"] for r in s.ctx.db.q("SELECT action FROM audit WHERE action LIKE 'BUDGET%' ORDER BY id")]
    assert actions == ["BUDGET_ALERT", "BUDGET_HARD_STOP"], "each alert fires once per day"
    blocked = s.ctx.db.one("SELECT COUNT(*) AS n FROM usage WHERE status='blocked_budget'")["n"]
    assert blocked == 2


def test_budget_resets_next_day(s):
    api = _metered(s, cap=5)
    for _ in range(3):
        s.ctx.llm.complete("mid", "sys", "x", agent="nova")
    assert s.ctx.llm.complete("mid", "sys", "x", agent="nova") is None
    s.clock.advance(minutes=24 * 60)
    assert s.ctx.llm.complete("mid", "sys", "x", agent="nova") is not None


def test_budget_is_per_team(s):
    _metered(s, cap=5)
    for _ in range(2):
        s.ctx.llm.complete("mid", "sys", "x", agent="nova")
    assert s.ctx.llm.meter.spent_today() == pytest.approx(6.0)
    other = s.ctx.db.for_org("desert-homes")
    r = other.one("SELECT COALESCE(SUM(cost_usd),0) AS s FROM usage WHERE organization_id=?", ("desert-homes",))
    assert float(r["s"]) == 0.0


def test_sofia_falls_back_to_template_when_budget_is_spent(s):
    _metered(s, cap=0)
    cid = s.lead(first_name="Kim", phone="9155550133", source="Website", inquiry_type="general")
    outs = [m for m in s.ctx.db.messages(cid, 5) if m["direction"] == "out"]
    assert outs and "Sofia" in outs[0]["body"], "client still gets the vetted template"
