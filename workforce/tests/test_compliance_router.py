"""The compliance gate (every lead text PASS/BLOCK, logged) and the CRM send router (route per team, log before send,
one retry, never a silent route switch)."""
from datetime import timedelta

from fakes import FakeCRM
from roi import send_router
from roi.agents import compliance, guardian, maestro, sofia
from roi.llm import LLM
from roi.util import loads


def _live(s, route, safe=("+19155550142",)):
    p = s.ctx.policy.data
    p["tenant"]["mode"] = "limited_live"
    p["courier"]["live_capabilities"] = ["client_message"]
    p["courier"]["send_route"] = route
    p["courier"]["safe_list"] = list(safe)
    p["consent"]["ai_disclosure"] = "first_message"
    p["consent"]["broker_name"] = "Example Realty"


def _lead(s, phone="9155550142", **kw):
    return s.lead(first_name="Rosa", phone=phone, crm_id=kw.pop("crm_id", "501"), **kw)


def decisions(s, cid):
    return [(r["decision"], loads(r["reasons"])) for r in
            s.ctx.db.q("SELECT decision, reasons FROM compliance_decisions WHERE contact_id=? ORDER BY created_at, id", (cid,))]


def test_every_lead_message_gets_a_logged_pass_or_block(s):
    cid = _lead(s, message="Hi, interested in homes in 79912")
    rows = decisions(s, cid)
    assert rows and all(d in ("PASS", "BLOCK") for d, _ in rows)
    p = s.ctx.db.one("SELECT id FROM proposals WHERE contact_id=? AND capability='client_message' AND decision='ALLOW'", (cid,))
    assert compliance.passed(s.ctx, p["id"])


def test_opt_out_on_one_team_suppresses_the_number_for_every_team(s):
    cid = _lead(s, message="Hi there")
    s.reply(cid, "STOP")
    assert compliance.suppressed_globally(s.ctx, "9155550142")
    other = s.ctx.__class__(db=s.ctx.db.for_org("desert-homes"), policy=s.ctx.policy, clock=s.ctx.clock, llm=None)
    c = {"id": "fake", "phone": "9155550142", "last_inbound_at": None, "owner": None}
    assert "OPTED_OUT_GLOBAL" in compliance.deterministic(other, c, {"kind": "outreach"})


def test_consent_table_counts_as_recorded_consent(s):
    cid = _lead(s, consent_sms=0)
    c = s.ctx.db.contact(cid)
    assert not guardian.has_consent(s.ctx, c)
    compliance.record_consent(s.ctx, cid, c["phone"], "website form with SMS checkbox")
    assert guardian.has_consent(s.ctx, s.ctx.db.contact(cid))


def test_two_unanswered_texts_in_7_days_stop_a_third(s):
    cid = _lead(s)
    for _ in range(2):
        s.ctx.db.add_message(s.ctx.now, cid, "out", "sms", "sofia", "hi")
    assert "UNANSWERED_CAP" in compliance.deterministic(s.ctx, s.ctx.db.contact(cid), {"kind": "outreach"})
    s.ctx.db.update_contact(cid, last_inbound_at=(s.ctx.now + timedelta(seconds=1)).isoformat())
    s.clock.advance(minutes=1)
    assert "UNANSWERED_CAP" not in compliance.deterministic(s.ctx, s.ctx.db.contact(cid), {"kind": "outreach"})


def test_paused_or_capped_number_blocks_proactive_texts(s):
    cid = _lead(s)
    c = s.ctx.db.contact(cid)
    num = compliance.sending_number(s.ctx, c)
    s.ctx.db.x("INSERT INTO number_health(organization_id,number,status,reason) VALUES(?,?,?,?)",
               (s.ctx.db.tenant, num, "paused", "opt-out rate 3%"))
    assert "NUMBER_PAUSED" in compliance.deterministic(s.ctx, c, {"kind": "outreach"})
    assert "NUMBER_PAUSED" not in compliance.deterministic(s.ctx, c, {"kind": "reply"}), "replies still go out"
    s.ctx.db.x("DELETE FROM number_health")
    s.ctx.policy.data["routing"]["outreach"]["per_number_daily_send_cap"] = 1
    sofia.send(s.ctx, cid, "outreach", extra={"campaign": "t"})
    assert "NUMBER_DAILY_CAP" in compliance.deterministic(s.ctx, s.ctx.db.contact(cid), {"kind": "outreach"})


def test_model_review_block_goes_to_a_person_with_the_fix(s):
    def api(key, body):
        return {"model": body["model"], "usage": {}, "content": [{"type": "text", "text":
                '{"decision":"BLOCK","reasons":["says the area has good schools"],"fix_hint":"drop the schools line","confidence":0.95}'}]}
    s.ctx.llm = LLM("k", s.ctx.policy.get("model_routing.models"), transport=api)
    s.ctx.__post_init__()
    cid = _lead(s)
    d, why = guardian.decide(s.ctx, "sofia", "client_message", cid,
                             {"text": "Hi Rosa, great area with good schools. Want to see it?", "kind": "reply", "channel": "sms"},
                             proposal_id="p-x")
    assert d == "REVIEW" and why[0] == "COMPLIANCE_REVIEW_BLOCK"
    row = s.ctx.db.one("SELECT decision, fix_hint FROM compliance_decisions WHERE proposal_id='p-x'")
    assert row["decision"] == "BLOCK" and row["fix_hint"] == "drop the schools line"
    assert s.ctx.db.one("SELECT model FROM agent_calls WHERE agent='compliance'")["model"] == "claude-haiku-5-5"


class FakeLofty:
    def __init__(self, fail=0):
        self.sent, self.fail = [], fail

    def send_sms(self, lead_id, content, phone_number=None):
        if self.fail:
            self.fail -= 1
            raise RuntimeError("Lofty send -> 500")
        self.sent.append((lead_id, content))
        return {"messageId": f"m{len(self.sent)}"}


def test_lofty_native_route_sends_from_the_crm_after_a_pass(s):
    _live(s, "lofty_native")
    s.ctx.lofty = FakeLofty()
    cid = _lead(s, message="Hi, are you there?")
    out = s.ctx.db.q("SELECT status, provider_ref, detail FROM outbox WHERE contact_id=? AND capability='client_message'", (cid,))
    assert out and out[0]["status"] == "sent" and out[0]["provider_ref"].startswith("lofty:")
    assert loads(out[0]["detail"])["route"] == "lofty_native"
    assert s.ctx.lofty.sent[0][0] == "501"


def test_not_on_safe_list_before_full_live(s):
    _live(s, "lofty_native", safe=())
    s.ctx.lofty = FakeLofty()
    cid = _lead(s, message="Hi")
    assert s.ctx.db.one("SELECT status FROM outbox WHERE contact_id=? AND capability='client_message'", (cid,))["status"] == "blocked"
    assert s.ctx.lofty.sent == []


def test_failure_retries_once_then_marks_failed_without_switching_routes(s):
    _live(s, "lofty_native")
    s.ctx.lofty = FakeLofty(fail=2)
    cid = _lead(s, message="Hi")
    o = s.ctx.db.one("SELECT id, status FROM outbox WHERE contact_id=? AND capability='client_message'", (cid,))
    assert o["status"] == "retrying"
    ev = s.ctx.db.one("SELECT run_after FROM events WHERE type='send.retry'")
    assert ev and ev["run_after"]
    s.clock.advance(seconds=61)
    maestro.process(s.ctx)
    o = s.ctx.db.one("SELECT status, detail FROM outbox WHERE id=?", (o["id"],))
    assert o["status"] == "failed" and loads(o["detail"])["route"] == "lofty_native"
    assert s.ctx.db.one("SELECT 1 FROM audit WHERE action='SEND_FAILED'")


def test_retry_succeeds_on_the_second_try(s):
    _live(s, "lofty_native")
    s.ctx.lofty = FakeLofty(fail=1)
    cid = _lead(s, message="Hi")
    s.clock.advance(seconds=61)
    maestro.process(s.ctx)
    assert s.ctx.db.one("SELECT status FROM outbox WHERE contact_id=? AND capability='client_message'", (cid,))["status"] == "sent"


class TagCRM(FakeCRM):
    def __init__(self):
        super().__init__()
        self.fields, self.tags = {}, {}

    def set_custom_field(self, crm_id, field, value):
        self.fields[(crm_id, field)] = value
        return crm_id

    def add_tag(self, crm_id, tag):
        self.tags.setdefault(crm_id, set()).add(tag)
        return crm_id

    def remove_tag(self, crm_id, tag):
        self.tags.get(crm_id, set()).discard(tag)
        return crm_id


def test_fub_automation_needs_confirmation_then_triggers_and_confirms_on_the_timeline(s):
    _live(s, "fub_automation")
    crm = TagCRM()
    s.ctx.crm = crm
    cid = _lead(s, message="Hi")
    o = s.ctx.db.one("SELECT status, detail FROM outbox WHERE contact_id=? AND capability='client_message'", (cid,))
    assert o["status"] == "retrying" and "FUB_AUTOMATION_NOT_CONFIRMED" in o["detail"]

    s.ctx.policy.data["courier"]["fub_automation"]["confirmed_by"] = "Isaiah Aranda"
    s.ctx.db.x("DELETE FROM outbox"); s.ctx.db.x("DELETE FROM events")
    sofia.send(s.ctx, cid, "reply", "When works for a quick call?")
    o = s.ctx.db.one("SELECT id, status FROM outbox WHERE contact_id=? AND capability='client_message'", (cid,))
    assert o["status"] == "crm_triggered"
    text = crm.fields[("501", "customRoiNextText")]
    assert "roi_send_now" in crm.tags["501"]
    crm.texts_by["501"] = [{"id": "t1", "incoming": False, "body": text}]
    assert send_router.confirm_triggered(s.ctx) == 1
    assert s.ctx.db.one("SELECT status FROM outbox WHERE id=?", (o["id"],))["status"] == "sent"
    assert "roi_send_now" not in crm.tags["501"], "tag removed after the send"


def test_unbuilt_routes_fail_loudly(s):
    _live(s, "boldtrail_campaign")
    cid = _lead(s, message="Hi")
    o = s.ctx.db.one("SELECT detail FROM outbox WHERE contact_id=? AND capability='client_message'", (cid,))
    assert "BOLDTRAIL_TRIGGER_NOT_CONFIRMED" in o["detail"]


def test_courier_refuses_a_live_send_without_a_compliance_pass(s):
    _live(s, "lofty_native")
    s.ctx.lofty = FakeLofty()
    cid = _lead(s)
    before = len(s.ctx.lofty.sent)
    held = s.ctx.propose("sofia", "client_message", cid, {"text": "Hi Rosa \u2014 quick question?", "kind": "reply", "channel": "sms"})
    assert held["decision"] == "REVIEW"
    from roi.agents import courier
    r = courier.execute(s.ctx, held["proposal_id"], "sofia", "client_message", cid, {"text": "hi", "kind": "reply"})
    assert r["status"] == "blocked" and len(s.ctx.lofty.sent) == before
