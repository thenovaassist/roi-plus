"""Census labels every contact into the ROI Outreach List; the Orchestrator plans the day from it; outreach works the plan."""
from datetime import timedelta

from test_census import _crm
from roi import outreach
from roi.agents import census, census_labels, orchestrator
from roi.util import iso, loads


def _labeled(s):
    crm = _crm(s)
    census.run(s.ctx)
    out = census_labels.run(s.ctx, full=True)
    return crm, out


def labels(s):
    r = census_labels.latest_run(s.ctx)
    return {x["crm_id"]: x for x in s.ctx.db.q("SELECT * FROM census_labels WHERE run_id=?", (r["run_id"],))}


def test_every_contact_gets_a_label_from_behavior_only(s):
    crm, out = _labeled(s)
    L = labels(s)
    assert out["labels"] == len(L) > 0
    seller = next(v for k, v in L.items() if k in crm.lists_by["10"])
    assert seller["segment"] == "seller" and seller["consent"] == "text_ok" and seller["contactable"]
    buyer = next(v for k, v in L.items() if k in crm.lists_by["11"])
    assert buyer["segment"] == "buyer" and buyer["consent"] == "unknown" and not buyer["contactable"], \
        "no recorded consent: never on the automated list"
    deal = next(v for k, v in L.items() if k in crm.lists_by["17"])
    assert not deal["contactable"], "a deal underway is never prospected"
    cols = set(s.ctx.db.q("SELECT * FROM census_labels LIMIT 1")[0].keys())
    assert not cols & {"race", "religion", "gender", "age", "ethnicity", "familial_status"}


def test_outreach_list_is_ranked_with_reasons_and_only_contactable(s):
    crm, out = _labeled(s)
    lst = census_labels.outreach_list(s.ctx, 500)
    L = labels(s)
    assert lst and all(L[r["crm_id"]]["contactable"] for r in lst)
    assert [r["rank"] for r in lst] == list(range(1, len(lst) + 1))
    assert float(lst[0]["score"]) >= float(lst[-1]["score"]) and lst[0]["reason"]
    assert lst[0]["segment"] == "seller", "stale consented sellers rank first in this book"
    rep = out["report"]
    assert rep["segment_sizes"]["seller"] > 0 and rep["hygiene"]["unknown_consent"] > 0 and rep["focus"] == "seller"


def test_daily_incremental_carries_unchanged_contacts_forward(s):
    crm, first = _labeled(s)
    s.clock.advance(minutes=60 * 24)
    second = census_labels.run(s.ctx, full=False)
    assert second["labels"] == first["labels"]


def test_labeling_runs_daily_at_its_time_and_fully_each_week(s):
    _labeled(s)
    go, full = census_labels.due(s.ctx)
    assert go is False or full is False


def test_day_plan_goes_top_down_within_caps(s):
    _labeled(s)
    s.ctx.policy.data["outreach"]["daily_total_cap"] = 5
    plan = orchestrator.plan(s.ctx)
    assert set(plan) >= {"date", "team_id", "assignments", "caps", "notes"}
    lst = census_labels.outreach_list(s.ctx, 5)
    assert [a["lead_id"] for a in plan["assignments"]] == [r["crm_id"] for r in lst]
    assert all(a["agent"] == "outreach" for a in plan["assignments"])
    assert s.ctx.db.one("SELECT summary FROM day_plans")["summary"].count("\n") == 4, "5-line summary"


def test_explore_share_goes_to_running_experiments(s):
    _labeled(s)
    s.ctx.policy.data["outreach"]["daily_total_cap"] = 10
    s.ctx.db.x("INSERT INTO experiments(id,organization_id,created_at,hypothesis,change_target,traffic_pct,min_sample,"
               "primary_metric,guardrail_metrics,autonomy,status) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
               ("exp1", s.ctx.db.tenant, iso(s.ctx.now), "anniversary opener lifts past clients", "segment:seller",
                20, 100, "appointment_rate", '["opt_out_rate","complaint_rate"]', "auto", "running"))
    plan = orchestrator.plan(s.ctx, force=True)
    tagged = [a for a in plan["assignments"] if a["experiment_id"] == "exp1"]
    assert len(tagged) == 2 and plan["explore_share"] == 2 and len(plan["assignments"]) <= 10
    assert {a["variant_id"] for a in tagged} == {"test", "control"}


def test_stale_census_means_a_reduced_plan_and_an_alert(s):
    _labeled(s)
    s.clock.advance(minutes=60 * 50)
    plan = orchestrator.plan(s.ctx, force=True)
    assert plan["reduced"] and plan["assignments"] == []
    assert s.ctx.db.one("SELECT 1 FROM audit WHERE action='REDUCED_PLAN'")


def test_outreach_works_the_day_plan_in_order(s):
    crm, _ = _labeled(s)
    s.ctx.policy.data["outreach"]["daily_total_cap"] = 3
    plan = orchestrator.plan(s.ctx)
    names = [c["name"] for c in outreach.campaigns(s.ctx)]
    assert names[0] == outreach.DAY_PLAN
    run = outreach.run_campaign(s.ctx, outreach.DAY_PLAN, report=False)
    texted = [s.ctx.db.contact(cid)["crm_id"] for cid in run["texted"]]
    assert texted == [a["lead_id"] for a in plan["assignments"]][: len(texted)] and texted
