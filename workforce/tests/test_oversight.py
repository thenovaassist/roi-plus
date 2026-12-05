"""Ledger, Monitor and Coach: internal, report to Chato, and can never loosen the protected rules."""
from datetime import timedelta

import pytest

from roi import versions
from roi.agents import oversight, sofia
from roi.routing import log_call
from roi.util import iso


def _exp(s, eid="exp1", autonomy="auto", target="segment:past_client", test_version=None, days_ago=0):
    s.ctx.db.x("INSERT INTO experiments(id,organization_id,created_at,hypothesis,change_target,test_version,traffic_pct,"
               "min_sample,primary_metric,guardrail_metrics,autonomy,status) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
               (eid, s.ctx.db.tenant, iso(s.ctx.now - timedelta(days=days_ago)), "h", target, test_version, 20, 3,
                "appointment_rate", '["opt_out_rate"]', autonomy, "running"))


def _arm(s, eid, variant, n, opt_out=0, reply=0):
    for i in range(n):
        cid = s.lead(first_name=f"{variant}{i}", phone=f"915556{abs(hash((eid, variant, i))) % 10000:04d}")
        sofia.send(s.ctx, cid, "reply", "What would work for you?", extra={"experiment_id": eid, "variant_id": variant})
        if i < opt_out:
            s.ctx.db.update_contact(cid, suppressed=1)
        if i < reply:
            s.ctx.db.add_message(s.ctx.now + timedelta(minutes=1), cid, "in", "sms", "lead", "yes")


def test_ledger_daily_is_one_line_when_all_clear_and_flags_problems(s):
    s.clock.advance(minutes=1)
    out = oversight.ledger_daily(s.ctx)
    assert out["text"].startswith("ROI DAILY") and "All clear" in out["text"]
    log_call(s.ctx, "sofia", "x", "T1", "claude-fable-5-2", cost=3.0, success=True)
    log_call(s.ctx, "sofia", "x", "T2", "claude-sonnet-5-5", cost=1.0, success=True)
    s.ctx.db.audit(s.ctx.now, "routing", "FABLE_CAP_FALLBACK")
    out = oversight.ledger_daily(s.ctx)
    assert out["rollup"]["fable_share_pct"] == 75.0
    assert any("Fable is 75.0%" in a for a in out["alerts"]) and any("fallback" in a for a in out["alerts"])
    assert "—" not in out["text"]


def test_ledger_slows_a_number_whose_opt_out_rate_is_too_high(s):
    s.ctx.policy.data["oversight"]["ledger"]["opt_out_min_sends"] = 3
    for i in range(4):
        cid = s.lead(first_name=f"L{i}", phone=f"91555577{i:02d}")
        if i < 2:
            s.ctx.db.update_contact(cid, suppressed=1)
    out = oversight.ledger_daily(s.ctx)
    assert any("opt-out rate" in a for a in out["alerts"])
    assert s.ctx.db.one("SELECT status FROM number_health")["status"] == "slowed"


def test_weekly_rundown_has_every_section(s):
    text = oversight.ledger_weekly(s.ctx)["text"]
    for section in ("TOTALS", "BY TEAM", "BY AGENT", "ESCALATIONS", "EXPERIMENTS", "ALERTS", "NEEDS YOUR APPROVAL"):
        assert section in text


def test_monitor_flags_demote_when_fable_shows_no_gain(s):
    s.ctx.policy.data["oversight"]["monitor"]["min_sample"] = 5
    for _ in range(5):
        log_call(s.ctx, "sofia", "outreach_draft", "T1", "claude-fable-5-2", success=True)
        log_call(s.ctx, "sofia", "outreach_draft", "T2", "claude-sonnet-5-5", success=True)
    flags = oversight.monitor_daily(s.ctx)["flags"]
    assert any(f["change"].startswith("DEMOTE outreach_draft") for f in flags)


def test_guardrail_breach_rolls_back_mid_experiment(s):
    _exp(s)
    _arm(s, "exp1", "control", 20)
    _arm(s, "exp1", "test", 20, opt_out=6)
    v = oversight.experiment_verdict(s.ctx, s.ctx.db.one("SELECT * FROM experiments WHERE id='exp1'"))
    assert v["verdict"] == "rollback" and v["guardrail_breach"]
    out = oversight.coach_morning(s.ctx)
    assert s.ctx.db.one("SELECT status FROM experiments WHERE id='exp1'")["status"] == "rolled_back"
    assert any("guardrail" in a for a in out["actions"])


def test_a_winner_waits_for_chato_until_the_trust_ramp_is_on(s):
    _exp(s)
    _arm(s, "exp1", "control", 3)
    _arm(s, "exp1", "test", 3, reply=2)
    s.ctx.db.x("UPDATE experiments SET primary_metric='reply_rate'")
    oversight.coach_morning(s.ctx)
    assert s.ctx.db.one("SELECT status FROM experiments WHERE id='exp1'")["status"] == "running"
    assert s.ctx.db.one("SELECT 1 FROM audit WHERE action='NEEDS_APPROVAL'")
    s.ctx.policy.data["oversight"]["coach"]["auto_promote"] = True
    oversight.coach_morning(s.ctx)
    assert s.ctx.db.one("SELECT status FROM experiments WHERE id='exp1'")["status"] == "promoted"


def test_coach_proposes_at_most_two_and_only_drafts(s):
    out = oversight.coach_morning(s.ctx)
    assert 0 < len(out["proposals"]) <= 2
    assert all(p["status"] == "proposed" for p in out["proposals"])
    assert oversight.approve_experiment(s.ctx, out["proposals"][0]["id"], "Isaiah Aranda") == "running"
    with pytest.raises(ValueError):
        oversight.approve_experiment(s.ctx, out["proposals"][1]["id"], "coach")


def test_coach_can_never_touch_protected_versions(s):
    versions.seed(s.ctx)
    assert versions.active(s.ctx, "compliance-gate") or versions.active(s.ctx, "conversation-brain")
    for name in ("nepq-lead-brain", "compliance-gate", "quiet-hours-rule", "consent-logic", "budget-caps"):
        with pytest.raises(versions.VersionError):
            versions.create_draft(s.ctx, name, "be pushier", "coach", kind="skill")
    vid = versions.create_draft(s.ctx, "nepq-message-drafting", "new opener variant", "coach", kind="skill")
    with pytest.raises(versions.VersionError):
        versions.activate(s.ctx, vid, "coach")
    versions.activate(s.ctx, vid, "Isaiah Aranda")
    assert versions.active(s.ctx, "nepq-message-drafting")["id"] == vid


def test_reports_go_to_chato_not_to_leads(s):
    s.ctx.policy.data["oversight"]["report_to"] = ["isaiah"]
    oversight.report(s.ctx, "ledger", "ROI DAILY · test · All clear")
    p = s.ctx.db.one("SELECT agent, capability, contact_id, decision FROM proposals WHERE agent='ledger'")
    assert p["capability"] == "agent_alert" and p["contact_id"] is None and p["decision"] == "ALLOW"
