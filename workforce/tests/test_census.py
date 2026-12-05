import json
"""Census maps the CRM before anyone reaches out; outreach works from its map."""
from datetime import timedelta

import pytest

from fakes import FakeCRM, person
from roi import outreach
from roi.agents import census


def _crm(s):
    crm = FakeCRM()
    s.ctx.crm = crm
    now = s.clock.now()
    ago = lambda d: (now - timedelta(days=d)).isoformat()
    crm.list_names = {"10": "Sellers - 2024 CMAs", "11": "Buyers Pre-Approved", "12": "Past Clients",
                      "13": "Trash / Bad Numbers", "14": "New Leads Today", "15": "Q3 follow up", "16": "Carla's hot list"}
    n = 0

    def add(list_id, count, *, consent=True, days=120, bad=False, tags=(), stage="Lead"):
        nonlocal n
        for _ in range(count):
            n += 1
            p = person(1000 + n, f"P{n}", f"9155{n:06d}", tags=(["sms consent"] if consent else []) + list(tags), bad=bad)
            p["last_activity"], p["stage"] = ago(days), stage
            crm.add_person(p, list_id)

    add("10", 40, days=200)                          # sellers, stale, consented: the best opportunity
    add("11", 20, days=60, consent=False)            # buyers, no consent recorded
    add("12", 15, days=400, stage="Past Client")     # past clients
    add("13", 30, bad=True)                          # trash
    add("14", 10, days=1)                            # brand-new leads (Baton's job)
    add("15", 12, days=150, tags=["Seller lead"])    # name says nothing; contents say sellers
    add("16", 5, days=30)                            # an agent's own list
    crm.pond_names = {"7": "Zillow Pond"}
    crm.ponds_by = {"7": crm.lists_by["11"][:8]}
    crm.stage_names = ["Lead", "Past Client", "Under Contract"]
    add("17", 3, days=10, stage="Under Contract")
    crm.list_names["17"] = "Hot sellers"
    crm.pipeline_defs = [{"id": "1", "name": "Buyers", "stages": [{"id": "a", "name": "Under Contract"}]}]
    crm.deals = {("1", "a"): 4}
    return crm


def test_census_labels_every_segment(s):
    _crm(s)
    m = census.survey(s.ctx)
    kinds = {x["name"]: (x["kind"], x["kind_from"]) for x in m["segments"]}
    assert kinds["Sellers - 2024 CMAs"] == ("seller", "name")
    assert kinds["Buyers Pre-Approved"] == ("buyer", "name")
    assert kinds["Past Clients"] == ("past_client", "name")
    assert kinds["Trash / Bad Numbers"] == ("excluded", "name")
    assert kinds["New Leads Today"] == ("new_leads", "name")
    assert kinds["Q3 follow up"] == ("seller", "sample"), "contents decide when the name says nothing"
    assert kinds["Carla's hot list"] == ("agent_list", "name")
    assert kinds["Pond: Zillow Pond"][0] in ("nurture", "buyer")
    assert m["pipelines"][0]["stages"][0]["deals"] == 4
    assert kinds["Stage: Lead"] == ("nurture", "name"), "generic CRM stages get a label, not 'unlabeled'"


def test_census_ranks_opportunities_and_never_proposes_trash_or_new_leads(s):
    _crm(s)
    m = census.run(s.ctx)
    assert m["opportunities"][0]["name"] == "Sellers - 2024 CMAs"
    proposed = {c["name"] for c in m["campaigns"]}
    assert "Census: Sellers - 2024 CMAs" in proposed
    assert not any("Trash" in n or "New Leads" in n or "Carla" in n for n in proposed)
    buyers = next(x for x in m["segments"] if x["name"] == "Buyers Pre-Approved")
    assert buyers["measures"]["consent_pct"] == 0 and "drafts for agents" in buyers["action"]
    assert all(c["status"] == "proposed" for c in m["campaigns"])
    report = census.render(m)
    assert "## Biggest opportunities" in report and "Sellers - 2024 CMAs" in report and "## Data gaps to fix" in report


def test_outreach_waits_for_the_map_then_works_approved_campaigns(s):
    _crm(s)
    s.ctx.policy.data["outreach"]["campaigns"] = []
    with pytest.raises(RuntimeError, match="roi census run"):
        outreach.require_map(s.ctx)
    census.run(s.ctx)
    assert outreach.campaigns(s.ctx) == [], "proposed is not approved"
    census.approve(s.ctx, "Isaiah Aranda", campaign="Sellers - 2024 CMAs")
    camps = outreach.campaigns(s.ctx)
    assert [c["name"] for c in camps] == ["Census: Sellers - 2024 CMAs"]
    run = outreach.run_campaign(s.ctx, camps[0]["name"], limit=5)
    assert run["counts"]["texted"] == 5
    texts = [m["body"] for m in s.ctx.db.q("SELECT body FROM messages WHERE direction='out'")]
    assert all("thinking about selling" in t for t in texts), "Census's label picks the seller wording"


def test_auto_kind_uses_census_labels(s):
    _crm(s)
    census.run(s.ctx)
    camp = {"name": "ROI Outreach", "crm_list_id": "12", "kind": "auto", "daily_budget": 3}
    s.ctx.policy.data["outreach"]["campaigns"] = [camp]
    outreach.run_campaign(s.ctx, "ROI Outreach")
    texts = [m["body"] for m in s.ctx.db.q("SELECT body FROM messages WHERE direction='out'")]
    assert texts and all("It's been a while" in t for t in texts), "past clients get the reactivation wording"


def test_approvals_survive_the_weekly_refresh(s):
    _crm(s)
    census.run(s.ctx)
    census.approve(s.ctx, "Isaiah Aranda", all_=True)
    assert not census.due(s.ctx)
    s.clock.advance(minutes=8 * 24 * 60)
    assert census.due(s.ctx)
    census.tick(s.ctx)
    assert all(c["status"] == "approved" for c in census.latest(s.ctx)["data"]["campaigns"])


def test_census_map_is_per_team(s):
    _crm(s)
    census.run(s.ctx)
    other = s.ctx.db.for_org("desert-homes")
    assert other.one("SELECT 1 FROM crm_map WHERE organization_id='desert-homes'") is None
    assert census.segment_kind(s.ctx, "10") == "seller"


def test_deals_underway_are_never_prospected(s):
    crm = _crm(s)
    m = census.survey(s.ctx)
    uc = next(x for x in m["segments"] if x["name"] == "Stage: Under Contract")
    assert uc["kind"] == "in_transaction" and uc["score"] == 0
    census.run(s.ctx)
    s.ctx.policy.data["outreach"]["campaigns"] = [{"name": "Hot", "crm_list_id": "17", "kind": "seller", "daily_budget": 9}]
    run = outreach.run_campaign(s.ctx, "Hot")
    assert run["counts"]["texted"] == 0 and run["counts"]["skipped"] == {"stage_not_for_outreach": 3}


def test_morning_report_goes_out_once_at_seven(s):
    from roi.agents import insight
    _crm(s)
    census.run(s.ctx)
    s.ctx.policy.data["insight"]["report_to"] = ["isaiah", "isacc"]
    s.lead(first_name="Maria", phone="9155550101", source="Instagram", message="Can I see the house this weekend?")
    assert insight.tick(s.ctx) is not None, "sim clock is 10:00, past 07:00: today's report goes out"
    msgs = [json.loads(r["payload"]) for r in s.ctx.db.q("SELECT payload FROM proposals WHERE agent='insight'")]
    assert [m["to"] for m in msgs] == ["isaiah", "isacc"]
    t = msgs[0]["text"]
    assert t.startswith("ROI morning report") and "1 new leads" in t and "1 hot handed off" in t
    assert "Top opportunity: Sellers - 2024 CMAs" in t and "Health: 0 failed jobs" in t
    assert insight.tick(s.ctx) is None, "once a day"
