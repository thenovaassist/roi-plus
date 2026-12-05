"""Census researches the CRM itself before any agent uses it, and every agent follows the route it writes."""
import io
import urllib.error
from datetime import timedelta

import pytest

from fakes import FakeCRM
from roi.agents import booker, census, census_research as cr, guardian
from roi.crm.base import CRMError
from roi.fub import FUB, FUBError


class ResearchCRM(FakeCRM):
    """A FUB-like CRM: reads work, webhooks need a registered system, appointments see only CRM-made events."""

    def __init__(self, role="Broker", webhooks_ok=False):
        super().__init__()
        self.role, self.webhooks_ok = role, webhooks_ok
        self.appts, self.created = [], []

    def whoami(self):
        return {"id": "1", "name": "ROI Assistant", "email": "roi@example.com", "role": self.role}

    def users(self):
        return [{"id": "17", "name": "Isacc", "email": "", "role": "Broker"}]

    def people(self, limit=25, offset=0):
        return list(self.people_by.values())[offset:offset + limit]

    def custom_fields(self):
        return [{"id": "1", "name": "customTimeframe", "label": "Timeframe", "type": "text"}]

    def appointment_types(self):
        return [{"id": "3", "name": "Buyer Consult"}]

    def appointments(self, user_id=None, start=None, end=None):
        return [a for a in self.appts if user_id is None or user_id in a["user_ids"]]

    def webhooks(self):
        if not self.webhooks_ok:
            raise CRMError("GET /webhooks -> 403: system key required")
        return []

    def create_appointment(self, crm_id, title, start, end, user_ids, invite_client=False, send_invitation=False,
                           type_id=None, description="", location=""):
        self.created.append({"crm_id": crm_id, "title": title, "start": start, "end": end, "user_ids": user_ids,
                             "invite_client": invite_client, "send_invitation": send_invitation})
        return "555"

    PROBES = {
        "people": lambda s: s.people(limit=1), "smart_lists": lambda s: s.lists(), "ponds": lambda s: s.ponds(),
        "pipelines": lambda s: s.pipelines(), "users": lambda s: s.users(),
        "text_messages": lambda s: s.texts("1"), "custom_fields": lambda s: s.custom_fields(),
        "appointment_types": lambda s: s.appointment_types(), "appointments": lambda s: s.appointments(),
        "webhooks": lambda s: s.webhooks(),
    }


class StubVault:
    def __init__(self, names):
        self._names = names

    def names(self):
        return list(self._names)

    def get(self, name, requester):
        return "x" if name in self._names else None


def _team(s, **kw):
    crm = ResearchCRM(**kw)
    s.ctx.crm = crm
    for a in s.ctx.policy.roster.get("team_leads", []) + s.ctx.policy.roster.get("agents", []):
        a["fub_user_id"] = {"isacc": 17, "carla": 21}.get(a["id"], a.get("fub_user_id"))
    return crm


def test_research_learns_fub_and_writes_routes(s):
    _team(s)
    prof = cr.research(s.ctx)
    r = {k: v["via"] for k, v in prof["routes"].items()}
    assert r["book_appointment"] == "crm", "an admin key books in the CRM"
    assert r["check_availability"] == "agent_confirm", "FUB can't see synced Google events"
    assert r["send_text"] == "twilio_branded", "FUB API cannot send texts"
    assert r["log_text"] == "crm" and r["create_task"] == "crm" and r["assign"] == "crm"
    assert r["new_lead_signal"] == "crm_polling", "no system key, no webhooks"
    assert r["listings"] == "none", "no approved MLS feed yet"
    assert prof["capabilities"]["read_appointments"]["ok"] is True
    assert prof["capabilities"]["send_text"]["ok"] is False
    assert prof["rate_limits"]["global"] == 250
    assert any("Google Calendar" in g for g in prof["gaps"]) and any("MLS" in g for g in prof["gaps"])
    assert cr.route(s.ctx, "book_appointment")["via"] == "crm"
    assert s.ctx.crm.created == [], "research only reads"


def test_agent_level_key_sends_writes_to_people(s):
    _team(s, role="Agent")
    prof = cr.research(s.ctx)
    assert prof["routes"]["book_appointment"]["via"] == "agent"
    assert prof["routes"]["add_note"]["via"] == "agent"
    assert any("not an admin" in g for g in prof["gaps"])


def test_webhooks_route_when_available(s):
    _team(s, webhooks_ok=True)
    assert cr.research(s.ctx)["routes"]["new_lead_signal"]["via"] == "crm_webhooks"


def test_unresearched_crm_routes_everything_to_people(s):
    crm = _team(s)
    crm.provider = "lofty"
    prof = cr.research(s.ctx)
    assert prof["routes"]["book_appointment"]["via"] == "agent"
    assert prof["routes"]["find_people"]["via"] == "agent"
    assert any("isn't researched" in g for g in prof["gaps"])


def test_route_is_safe_before_any_research(s):
    assert cr.route(s.ctx, "book_appointment")["via"] == "agent"
    assert cr.route(s.ctx, "listings")["via"] == "agent"


class OkMLS:
    def __init__(self, ok=True):
        self.ok = ok

    def probe(self):
        return {"ok": self.ok, "detail": "read ok" if self.ok else "MLS feed GET Property -> 401"}


def test_mls_feed_only_when_approved_with_token_url_and_a_good_read(s):
    _team(s)
    mls = s.ctx.policy.data["integrations"]["mls"]
    mls.update(provider="bridge", feed_type="broker_back_office", status="approved", approved_uses=["buyer_matching"])
    assert cr.research(s.ctx)["routes"]["listings"]["via"] == "none", "approved but no token"
    s.ctx.vault = StubVault(["MLS_FEED_TOKEN"])
    s.clock.advance(minutes=1)
    r = cr.research(s.ctx)["routes"]["listings"]
    assert r["via"] == "none" and "base_url" in r["why"]
    mls["base_url"] = "https://api.example-vendor.com/reso/odata"
    s.ctx.mls = OkMLS(ok=False)
    s.clock.advance(minutes=1)
    assert "test read failed" in cr.research(s.ctx)["routes"]["listings"]["why"]
    s.ctx.mls = OkMLS()
    s.clock.advance(minutes=1)
    assert cr.research(s.ctx)["routes"]["listings"]["via"] == "mls_feed"


def test_census_tick_researches_before_mapping(s):
    _team(s)
    census.tick(s.ctx)
    assert cr.latest(s.ctx) is not None and census.latest(s.ctx) is not None
    order = [r["action"] for r in s.ctx.db.q("SELECT action FROM audit WHERE action IN ('CRM_PROFILE','CRM_MAP') ORDER BY id")]
    assert order[:2] == ["CRM_PROFILE", "CRM_MAP"]
    assert not cr.due(s.ctx)


def test_booker_asks_the_agent_to_confirm_when_the_crm_cant_see_their_calendar(s):
    crm = _team(s)
    cr.research(s.ctx)
    cid = s.lead(first_name="Maria", phone="9155550199", crm_id="777")
    db = s.ctx.db
    slots = booker.offer(s.ctx, cid, "buyer_consult")
    assert len(slots) == 2
    offered = db.one("SELECT 1 FROM proposals WHERE contact_id=? AND capability='client_message' AND payload LIKE ?",
                     (cid, '%"kind": "slots"%'))
    assert offered is None, "no times go to the client until the agent confirms (Baton's holding text is fine)"
    h = db.one("SELECT reason FROM handoffs WHERE contact_id=?", (cid,))
    assert h["reason"] == "APPOINTMENT_TIMES_NEED_AGENT_CONFIRM"
    note = db.one("SELECT payload FROM proposals WHERE contact_id=? AND capability='crm_note' AND payload LIKE ?",
                  (cid, "%suggested appointment times%"))
    assert note is not None


def test_booker_reads_crm_busy_time(s):
    crm = _team(s)
    cr.research(s.ctx)
    s.ctx.policy.data["integrations"]["calendar_file"] = False
    people = ["isacc"]
    free = booker.find_slots(s.ctx, "buyer_consult", people, booker.crm_busy(s.ctx, people))
    first = free[0]
    crm.appts.append({"id": "1", "title": "Listing appt", "start": first[0].isoformat(), "end": first[1].isoformat(),
                      "user_ids": ["17"], "person_ids": []})
    again = booker.find_slots(s.ctx, "buyer_consult", people, booker.crm_busy(s.ctx, people))
    assert first not in again, "a CRM appointment blocks that time"


def test_booking_goes_through_guardian_and_lands_in_the_crm_with_the_agent_invited(s):
    crm = _team(s)
    cr.research(s.ctx)
    cid = s.lead(first_name="Ana", phone="9155550198", crm_id="778")
    start = s.ctx.now + timedelta(days=1)
    res = booker.book(s.ctx, cid, start, start + timedelta(hours=1), agent_confirmed=True)
    assert res["decision"] == "ALLOW" and res["result"]["status"] == "shadow_sent"
    assert crm.created == [], "shadow mode books nothing"

    p = s.ctx.policy.data
    p["tenant"]["mode"] = "limited_live"
    p["courier"]["live_capabilities"] = ["crm_appointment"]
    res = booker.book(s.ctx, cid, start, start + timedelta(hours=1), agent_confirmed=True)
    assert res["result"]["status"] == "sent"
    made = crm.created[0]
    assert "17" in made["user_ids"], "the agent is invited, so it reaches their synced calendar"
    assert made["invite_client"] is False and made["send_invitation"] is False


def test_guardian_blocks_crm_bookings_that_would_contact_the_client_or_skip_confirmation(s):
    _team(s)
    cid = s.lead(first_name="Leo", phone="9155550197", crm_id="779")
    base = {"title": "x", "start": "a", "end": "b", "user_ids": ["17"]}
    _, why = guardian.decide(s.ctx, "booker", "crm_appointment", cid, {**base, "send_invitation": True})
    assert "CRM_INVITATION_WOULD_CONTACT_CLIENT" in why
    _, why = guardian.decide(s.ctx, "booker", "crm_appointment", cid, {**base, "invite_client": True})
    assert "CRM_CLIENT_INVITE_NOT_ALLOWED" in why
    _, why = guardian.decide(s.ctx, "booker", "crm_appointment", cid, {**base, "availability": "agent_confirm"})
    assert "TIME_NOT_CONFIRMED_BY_AGENT" in why
    _, why = guardian.decide(s.ctx, "sofia", "crm_appointment", cid, base)
    assert "CAPABILITY_NOT_ALLOWED" in why


def _http_429(retry_after):
    return urllib.error.HTTPError("u", 429, "Too Many", {"Retry-After": str(retry_after)}, io.BytesIO(b"slow down"))


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_fub_client_waits_out_a_429_then_retries(monkeypatch):
    calls, slept = [], []

    def fake_open(req, timeout=30):
        calls.append(req.full_url)
        if len(calls) == 1:
            raise _http_429(2)
        return _Resp(b'{"people": []}')

    monkeypatch.setattr("urllib.request.urlopen", fake_open)
    f = FUB("k", sleep=slept.append)
    assert f.people() == [] and slept == [2.0] and len(calls) == 2


def test_fub_client_gives_up_on_a_long_retry_after(monkeypatch):
    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout=30: (_ for _ in ()).throw(_http_429(120)))
    with pytest.raises(FUBError) as e:
        FUB("k", sleep=lambda s: None).people()
    assert e.value.status == 429
