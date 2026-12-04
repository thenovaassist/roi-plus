"""CRM adapter contract, consent rules, and Sofia outreach (campaign runs + summaries)."""
import json
from datetime import timedelta

import pytest

from fakes import FakeCRM, FakeTwilio, person
from roi import outreach
from roi.agents import atlas, maestro
from roi.crm import CRMNotSupported, connect, to_contact
from roi.crm.fub import FUBAdapter


# ---------------------------------------------------------------- adapter

class RawFUB:
    """Stands in for the low-level FUB client: returns FUB's own JSON shapes."""
    def person(self, pid):
        return {"id": 42, "firstName": "Maria", "lastName": "G", "source": "Zillow", "stage": "Lead",
                "assignedUserId": 17, "tags": ["sms consent", {"name": "Sellers"}],
                "phones": [{"value": "(915) 555-0100", "type": "Home", "isBad": True},
                           {"value": "(915) 555-0101", "type": "Mobile"}],
                "emails": [{"value": "maria@example.com"}], "created": "2026-11-01T10:00:00Z"}

    def calls(self, pid, limit):
        return [{"id": 9, "userId": 17, "created": "2026-12-04T17:00:00Z", "isIncoming": False}]

    def text_messages(self, pid, limit):
        return [{"id": 5, "userId": None, "isIncoming": True, "message": "yes call me", "created": "2026-12-04T17:01:00Z"}]

    def _req(self, method, path, params=None, body=None):
        if path == "/smartLists":
            return {"smartlists": [{"id": 69, "name": "Sellers List"}]}
        return {"people": [self.person(1)]}


def test_fub_adapter_speaks_the_contract():
    a = FUBAdapter(RawFUB())
    p = a.person("42")
    assert p["crm_id"] == "42" and p["assigned_user_id"] == "17" and p["tags"] == ["sms consent", "Sellers"]
    assert p["phones"][0]["bad"] and p["link"].endswith("/2/people/view/42")
    c = to_contact(p, {"17": "carla"})
    assert c["phone"] == "(915) 555-0101", "the bad number is never used"
    assert c["owner"] == "carla"
    assert a.calls("42")[0] == {"id": "9", "user_id": "17", "created": "2026-12-04T17:00:00Z", "incoming": False}
    assert a.texts("42")[0]["body"] == "yes call me" and a.texts("42")[0]["incoming"]
    assert a.lists() == [{"id": "69", "name": "Sellers List"}]
    assert a.list_people("69")[0]["first_name"] == "Maria"


def test_other_crms_say_what_is_missing_instead_of_failing_quietly(s):
    s.ctx.policy.data.setdefault("crm", {})["provider"] = "lofty"
    with pytest.raises(CRMNotSupported, match="lofty adapter is not built yet"):
        connect(s.ctx.policy, None)


# ---------------------------------------------------------------- consent

def test_consent_is_never_assumed(s):
    cid = atlas.upsert_contact(s.ctx, {"crm_id": "1", "first_name": "Old", "phone": "9155550111", "source": "Zillow"})
    assert s.ctx.db.contact(cid)["consent_sms"] == 0


def test_consent_from_tag_or_broker_confirmed_source(s):
    a = atlas.upsert_contact(s.ctx, {"crm_id": "2", "first_name": "Tag", "phone": "9155550112", "tags": ["SMS Consent"]})
    s.ctx.policy.data["consent"]["consented_sources"] = ["Website"]
    b = atlas.upsert_contact(s.ctx, {"crm_id": "3", "first_name": "Form", "phone": "9155550113", "source": "website"})
    assert s.ctx.db.contact(a)["consent_sms"] == 1 and s.ctx.db.contact(b)["consent_sms"] == 1


def test_replying_to_a_client_who_texted_first_needs_no_consent_record(s):
    cid = s.lead(first_name="Ana", phone="9155550114", source="Website", consent_sms=0,
                 message="Looking for 3 bed under 290k in 79936, maybe in 5 months")
    outs = [m for m in s.ctx.db.messages(cid, 10) if m["direction"] == "out"]
    assert outs, "answering a client's own text is allowed"


# ---------------------------------------------------------------- outreach

def _team(s, n_consent=6, n_no_consent=3, list_id="69"):
    crm = FakeCRM()
    s.ctx.crm = crm
    p = s.ctx.policy
    p.data["outreach"]["campaigns"] = [{"name": "Sellers", "crm_list_id": list_id, "kind": "seller",
                                        "window": ["09:00", "12:00"], "daily_budget": 5}]
    p.data["outreach"]["team_email_domains"] = ["@lightbourngroup.com"]
    p.data["outreach"]["report_to"] = ["isaiah"]
    i = 0
    for k in range(n_consent):
        i += 1
        crm.add_person(person(100 + i, f"Seller{i}", f"915555{1000 + i}", tags=["sms consent"]), list_id)
    for k in range(n_no_consent):
        i += 1
        crm.add_person(person(100 + i, f"Cold{i}", f"915555{1000 + i}"), list_id)
    crm.add_person(person(900, "Teammate", "9155559000", email="carla@lightbourngroup.com"), list_id)
    crm.add_person(person(901, "Dnc", "9155559001", tags=["DNC"]), list_id)
    crm.add_person(person(902, "Badnum", "9155559002", bad=True), list_id)
    return crm


def test_outreach_texts_within_budget_and_skips_the_right_people(s):
    _team(s)
    run = outreach.run_campaign(s.ctx, "Sellers", limit=10)
    c = run["counts"]
    assert c["texted"] == 5, "stops at the campaign's daily budget"
    texts = [m["body"] for m in s.ctx.db.q("SELECT body FROM messages WHERE direction='out'")]
    assert all("Sofia, the AI assistant for The Lightbourn Group" in t and "Reply STOP" in t for t in texts)
    assert all("selling your home" in t for t in texts)
    assert run["summary"].startswith("Sofia outreach, Sellers: 5 texted (shadow")


def test_outreach_holds_no_consent_contacts_as_drafts_for_agents(s):
    _team(s, n_consent=2, n_no_consent=3)
    run = outreach.run_campaign(s.ctx, "Sellers", limit=10)
    c = run["counts"]
    assert c["texted"] == 2 and c["drafts_need_consent"] == 3
    assert c["skipped"] == {"team_member": 1, "dnc_tag": 1, "no_textable_number": 1}
    assert run["drafts"][0]["text"].startswith("Hi Cold") and run["drafts"][0]["link"]
    sent_to = {r["contact_id"] for r in s.ctx.db.q("SELECT contact_id FROM messages WHERE direction='out'")}
    cold = {r["id"] for r in s.ctx.db.q("SELECT id FROM contacts WHERE first_name LIKE 'Cold%'")}
    assert not (sent_to & cold), "no automated text without consent"


def test_outreach_continues_down_the_list_and_respects_cooldown(s):
    _team(s, n_consent=8, n_no_consent=0)
    s.ctx.policy.data["outreach"]["campaigns"][0]["daily_budget"] = 100
    first = outreach.run_campaign(s.ctx, "Sellers", limit=3)
    second = outreach.run_campaign(s.ctx, "Sellers", limit=3)
    names = [r["first_name"] for r in s.ctx.db.q(
        "SELECT c.first_name FROM messages m JOIN contacts c ON c.id=m.contact_id WHERE m.direction='out' ORDER BY m.id")]
    assert names == ["Seller1", "Seller2", "Seller3", "Seller4", "Seller5", "Seller6"], "next pass picks up where it stopped"
    s.ctx.db.x("DELETE FROM seen WHERE provider='outreach_offset'")  # back to the top of the list
    again = outreach.run_campaign(s.ctx, "Sellers", limit=3)
    assert again["counts"]["skipped"].get("texted_recently", 0) >= 3, "nobody is texted twice inside the cooldown"


def test_outreach_report_counts_replies_and_hot_handoffs(s):
    _team(s, n_consent=3, n_no_consent=1)
    outreach.run_campaign(s.ctx, "Sellers", limit=10)
    seller1 = s.ctx.db.one("SELECT id FROM contacts WHERE first_name='Seller1'")["id"]
    seller2 = s.ctx.db.one("SELECT id FROM contacts WHERE first_name='Seller2'")["id"]
    s.wait(minutes=30)
    s.reply(seller1, "Yes, can you call me today? Thinking of listing next month")
    s.reply(seller2, "STOP")
    r = outreach.report(s.ctx)
    assert r["totals"]["texted"] == 3 and len(r["replied"]) == 2 and r["opted_out"] == 1
    assert len(r["hot"]) == 1 and r["hot"][0].startswith("Seller1")
    assert "3 texted, 2 replied, 1 hot handed to agents, 1 opted out, 1 drafts need consent" in r["summary"]


def test_auto_outreach_runs_only_inside_its_window_and_texts_the_summary(s):
    _team(s, n_consent=4, n_no_consent=0)
    s.ctx.policy.data["outreach"]["auto"] = True
    # Simulator starts Thursday 10:00 local: inside the 09:00-12:00 window.
    runs = outreach.tick(s.ctx)
    assert len(runs) == 1 and runs[0]["counts"]["texted"] == 4
    assert outreach.tick(s.ctx) == [], "waits minutes_between_runs before the next pass"
    s.wait(minutes=2 * 60 + 5)  # 12:05, window closed
    assert outreach.tick(s.ctx) == []
    s.clock.advance(minutes=6 * 60)  # after 18:00: the daily summary goes to report_to
    outreach.tick(s.ctx)
    alerts = s.ctx.db.q("SELECT pr.payload FROM proposals pr WHERE pr.agent='insight'")
    assert len(alerts) == 1 and "ROI outreach today (Sellers): 4 texted" in json.loads(alerts[0]["payload"])["text"]
    outreach.tick(s.ctx)
    assert len(s.ctx.db.q("SELECT 1 FROM proposals WHERE agent='insight'")) == 1, "one summary a day"


def test_a_quick_reply_to_outreach_is_not_missed(s):
    """The reader used to mark everything seen on its first look at a contact, so a reply that came in
    before the first poll after Sofia's text was dropped."""
    crm = _team(s, n_consent=1, n_no_consent=0)
    outreach.run_campaign(s.ctx, "Sellers", limit=1)
    cid = s.ctx.db.one("SELECT id FROM contacts WHERE first_name='Seller1'")["id"]
    first_out = s.ctx.db.one("SELECT at FROM messages WHERE contact_id=? AND direction='out'", (cid,))["at"]
    s.clock.advance(seconds=20)
    crm.texts_by["101"] = [
        {"id": "t-old", "user_id": "11", "created": "2026-01-02T10:00:00+00:00", "incoming": True, "body": "old history"},
        {"id": "t-new", "user_id": None, "created": s.clock.now().isoformat(), "incoming": True, "body": "Who is this?"}]
    assert atlas.poll_replies(s.ctx) == 1
    maestro.process(s.ctx)
    ins = [m["body"] for m in s.ctx.db.messages(cid, 10) if m["direction"] == "in"]
    assert ins == ["Who is this?"]
