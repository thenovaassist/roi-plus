"""Baton live (Twilio alerts + FUB claim watcher) and the approved AI disclosure."""
import json
from datetime import timedelta

from roi.agents import atlas, baton, maestro
from roi.providers.twilio import Twilio, TwilioError, e164, segments


# ---------------------------------------------------------------- fakes

class FakeTwilio:
    def __init__(self):
        self.sent = []

    def send_sms(self, from_, to, body, status_callback=None):
        self.sent.append({"from": from_, "to": to, "body": body})
        return {"sid": f"SM{len(self.sent):04d}", "status": "queued", "segments": segments(body)}


class FakeFUB:
    def __init__(self):
        self.people, self.calls_by, self.texts_by, self.logged = {}, {}, {}, []

    def person(self, pid):
        return self.people.get(str(pid), {"id": pid})

    def calls(self, pid, limit=10):
        return self.calls_by.get(str(pid), [])

    def text_messages(self, pid, limit=10):
        return self.texts_by.get(str(pid), [])

    def log_text(self, pid, message, to_number, from_number, is_incoming=False):
        self.logged.append((pid, message, to_number))
        return {"id": len(self.logged)}


def _baton_live(s):
    """Lightbourn with Baton's alerts live and everything client-facing still in shadow."""
    p = s.ctx.policy
    p.data["tenant"]["mode"] = "limited_live"
    p.data["courier"]["live_capabilities"] = ["agent_alert"]
    p.data["courier"]["twilio"] = {"alerts_from": "+19155550100", "clients_from": "+19155550199"}
    fub_ids = {"carla": 11, "bryan": 12, "victoria": 13, "jacob": 14, "marian": 15, "isaiah": 1, "isacc": 2}
    for a in s.ctx.policy.roster["agents"] + s.ctx.policy.roster["team_leads"]:
        if a["id"] in fub_ids:
            a["fub_user_id"] = fub_ids[a["id"]]
            a["phone"] = f"915555{fub_ids[a['id']]:04d}"
    s.ctx.twilio = FakeTwilio()
    return s.ctx.twilio


def _outbox(s, capability):
    return s.ctx.db.q("SELECT status, detail FROM outbox WHERE capability=? ORDER BY at", (capability,))


# ---------------------------------------------------------------- Twilio provider

def test_twilio_provider_posts_form_with_basic_auth():
    calls = []
    t = Twilio("AC123", "tok", transport=lambda url, auth, form: calls.append((url, auth, form)) or {"sid": "SM1", "status": "queued", "num_segments": "1"})
    r = t.send_sms("+19155550100", "(915) 555-0101", "Hi")
    assert r == {"sid": "SM1", "status": "queued", "segments": 1}
    url, auth, form = calls[0]
    assert url.endswith("/Accounts/AC123/Messages.json") and form["To"] == "+19155550101"


def test_twilio_refuses_bad_numbers():
    t = Twilio("AC1", "tok", transport=lambda *a: {})
    for bad in ("123", "", None):
        try:
            t.send_sms("+19155550100", bad, "x")
            assert False, "should refuse"
        except TwilioError:
            pass
    assert e164("+52 656 123 4567") == "+526561234567"


def test_segments_gsm_vs_spanish_accents():
    assert segments("a" * 160) == 1 and segments("a" * 161) == 2
    assert segments("á" * 70) == 1 and segments("á" * 71) == 2, "accents drop a text to 70-character segments"
    assert segments("Sofia - plain hyphen") == 1 and segments("Sofia – en dash" + "a" * 60) == 2


# ---------------------------------------------------------------- Baton live

def test_baton_alerts_go_out_by_twilio_and_clients_stay_in_shadow(s):
    tw = _baton_live(s)
    cid = s.lead(first_name="Maria", phone="9155550101", source="Instagram", fub_id="900",
                 message="Can I see the house in 79928 this weekend? 3 bed under 310k")
    alerts = _outbox(s, "agent_alert")
    assert alerts and all(a["status"] == "sent" for a in alerts)
    assert tw.sent and tw.sent[0]["from"] == "+19155550100" and tw.sent[0]["to"].startswith("+1915555")
    body = tw.sent[0]["body"]
    assert "Maria" in body and "people/view/900" in body and "Claim it in FUB" in body
    assert segments(body) <= 2
    clients = _outbox(s, "client_message")
    assert clients and all(c["status"] == "shadow_sent" for c in clients), "Sofia never texts a client from Baton-live"
    assert not any(m["to"] == "+19155550101" for m in tw.sent)


def test_alert_to_agent_without_phone_fails_loudly(s):
    tw = _baton_live(s)
    for a in s.ctx.policy.roster["agents"]:
        a.pop("phone", None)
    s.lead(first_name="Luis", phone="9155550107", message="Can you call me?")
    alerts = _outbox(s, "agent_alert")
    assert alerts and all(a["status"] == "failed" and "NO_AGENT_PHONE" in a["detail"] for a in alerts)
    assert tw.sent == []


def test_fub_claim_stops_rotation(s):
    _baton_live(s)
    fub = FakeFUB()
    s.ctx.fub = fub
    fub.people["901"] = {"id": 901, "assignedUserId": 2}  # pond owner before the handoff
    cid = s.lead(first_name="Ana", phone="9155550102", fub_id="901", message="Can you call me today?")
    assert atlas.watch_handoffs(s.ctx) == 0, "first look records who owned the lead"
    s.wait(minutes=1)
    fub.people["901"] = {"id": 901, "assignedUserId": 12}  # Bryan claims it in FUB
    assert atlas.watch_handoffs(s.ctx) == 1
    maestro.process(s.ctx)
    h = s.ctx.db.one("SELECT * FROM handoffs WHERE contact_id=?", (cid,))
    assert h["state"] == "accepted" and h["owner"] == "bryan"
    before = len(_outbox(s, "agent_alert"))
    s.wait(minutes=20)
    assert not s.ctx.db.q("SELECT 1 FROM audit WHERE action LIKE 'INCIDENT%'"), "no escalation after a claim"
    assert atlas.watch_handoffs(s.ctx) == 0, "a claim is acted on once"


def test_fub_call_logs_first_call_and_pauses_sofia(s):
    _baton_live(s)
    fub = FakeFUB()
    s.ctx.fub = fub
    cid = s.lead(first_name="Tom", phone="9155550103", fub_id="902", message="Can you call me?")
    atlas.watch_handoffs(s.ctx)
    s.wait(minutes=2)
    at = (s.clock.now()).isoformat()
    fub.calls_by["902"] = [{"id": 77, "userId": 11, "created": at, "isIncoming": False}]
    assert atlas.watch_handoffs(s.ctx) == 1
    maestro.process(s.ctx)
    h = s.ctx.db.one("SELECT * FROM handoffs WHERE contact_id=?", (cid,))
    assert h["owner"] == "carla" and h["first_call_at"]
    assert s.ctx.db.contact(cid)["paused_until"], "human contact pauses automation"


def test_calls_before_the_handoff_and_by_strangers_are_ignored(s):
    _baton_live(s)
    fub = FakeFUB()
    s.ctx.fub = fub
    cid = s.lead(first_name="Eva", phone="9155550104", fub_id="903", message="Can you call me?")
    old = (s.clock.now() - timedelta(days=3)).isoformat()
    fub.calls_by["903"] = [{"id": 1, "userId": 11, "created": old}, {"id": 2, "userId": 999, "created": s.clock.now().isoformat()}]
    atlas.watch_handoffs(s.ctx)
    assert atlas.watch_handoffs(s.ctx) == 0


# ---------------------------------------------------------------- AI disclosure

def _first_text(s, cid):
    return [m for m in s.ctx.db.messages(cid, 10) if m["direction"] == "out"][0]["body"]


def test_first_text_discloses_ai_team_and_opt_out(s):
    cid = s.lead(first_name="Kim", phone="9155550133", source="Website", inquiry_type="general")
    t = _first_text(s, cid)
    assert "Sofia, the AI assistant for The Lightbourn Group" in t and "Reply STOP to opt out." in t


def test_first_text_names_the_broker_once_set(s):
    s.ctx.policy.data["consent"]["broker_name"] = "Example Realty"
    cid = s.lead(first_name="Kim", phone="9155550133", source="Website", inquiry_type="general")
    assert "The Lightbourn Group with Example Realty" in _first_text(s, cid)


def test_spanish_first_text(s):
    cid = s.lead(first_name="Lucia", phone="9155550134", source="Website", inquiry_type="general",
                 message="Hola, busco una casa para mi familia en unos meses")
    texts = [m["body"] for m in s.ctx.db.messages(cid, 10) if m["direction"] == "out"]
    assert any("asistente de IA" in t and "Responde STOP" in t for t in texts) or \
        s.ctx.db.one("SELECT 1 FROM handoffs WHERE contact_id=?", (cid,)), texts


def test_are_you_a_bot_gets_the_truth(s):
    cid = s.lead(first_name="Kim", phone="9155550133", source="Website", inquiry_type="general")
    s.wait(minutes=5)
    s.reply(cid, "wait, are you a bot?")
    last = [m for m in s.ctx.db.messages(cid, 10) if m["direction"] == "out"][-1]["body"]
    assert last.startswith("Yes, I'm Sofia, an AI assistant for The Lightbourn Group")


def test_spanish_bot_question():
    from roi.agents.sofia import is_bot_question
    assert is_bot_question("¿Eres un bot?") and is_bot_question("is this a real person")
    assert not is_bot_question("I want to see the house")


def test_later_texts_are_signed(s):
    cid = s.lead(first_name="Kim", phone="9155550133", source="Website", inquiry_type="general")
    s.wait(minutes=5)
    s.reply(cid, "Probably 5 months, our lease ends in May")
    last = [m for m in s.ctx.db.messages(cid, 10) if m["direction"] == "out"][-1]["body"]
    assert last.endswith(" - Sofia (AI), The Lightbourn Group")


def test_live_texting_blocked_until_broker_name_and_disclosure_are_set(s):
    p = s.ctx.policy
    p.data["tenant"]["mode"] = "limited_live"
    p.data["courier"]["live_capabilities"] = ["client_message"]
    cid = s.lead(first_name="Kim", phone="9155550133", source="Website", inquiry_type="general")
    reasons = json.loads(s.ctx.db.one("SELECT reason_codes FROM proposals WHERE contact_id=?", (cid,))["reason_codes"])
    assert "LIVE_GATE_AI_DISCLOSURE_UNSET" in reasons and "LIVE_GATE_BROKER_NAME_UNSET" in reasons


def test_human_approved_only_sends_every_text_to_review(s):
    s.ctx.policy.data["consent"]["ai_disclosure"] = "human_approved_only"
    cid = s.lead(first_name="Kim", phone="9155550133", source="Website", inquiry_type="general")
    row = s.ctx.db.one("SELECT decision, reason_codes FROM proposals WHERE contact_id=?", (cid,))
    assert row["decision"] == "REVIEW" and "HUMAN_APPROVAL_REQUIRED" in row["reason_codes"]


def test_guardian_catches_a_first_text_without_disclosure(s):
    from roi.agents import guardian
    cid = s.lead(first_name="Kim", phone="9155550133", source="Website", inquiry_type="general")
    bad = {"kind": "connect", "text": "Hi Kim, it's Sofia. What are you looking for?", "channel": "sms"}
    assert set(guardian.disclosure_review(s.ctx, bad)) >= {"MISSING_AI_DISCLOSURE", "MISSING_TEAM_NAME", "MISSING_OPT_OUT"}


# ---------------------------------------------------------------- Twilio client texts (after sign-off)

def _texting_live(s, safe):
    tw = _baton_live(s)
    p = s.ctx.policy
    p.data["consent"]["ai_disclosure"] = "first_message"
    p.data["consent"]["broker_name"] = "Example Realty"
    p.data["courier"]["live_capabilities"] = ["agent_alert", "client_message"]
    p.data["courier"]["safe_list"] = safe
    s.ctx.fub = FakeFUB()
    return tw


def test_before_full_live_only_safe_list_numbers_get_client_texts(s):
    tw = _texting_live(s, safe=["+19155550133"])
    ok = s.lead(first_name="Kim", phone="9155550133", source="Website", inquiry_type="general", fub_id="950")
    no = s.lead(first_name="Lee", phone="9155550144", source="Website", inquiry_type="general", fub_id="951")
    assert [m["to"] for m in tw.sent] == ["+19155550133"]
    assert s.ctx.fub.logged and s.ctx.fub.logged[0][0] == "950", "sent texts are logged on the FUB timeline"
    st = s.ctx.db.one("SELECT status, detail FROM outbox WHERE contact_id=? AND capability='client_message'", (no,))
    assert st["status"] == "blocked" and "NOT_ON_SAFE_LIST_BEFORE_LIVE" in st["detail"]
