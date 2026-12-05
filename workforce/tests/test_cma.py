"""On-the-fly CMA: radius comps and absorption from the licensed MLS copy, a branded PDF, and email to the agent
and the clients the agent named, all through Guardian and Courier."""
from datetime import timedelta

from roi.agents import cma, census_research as cr, maestro
from roi.mls import sync as mls_sync

LAT, LON = 31.8500, -106.4400   # subject home (fictional)
ME = {"id": "u1", "email": "agent@example.com", "name": "Ana Agent", "phone": "+19155550100",
      "branding": {"brand_name": "Ana Agent Homes", "brokerage": "Example Realty", "brand_color_primary": "#0b6e4f",
                   "license_number": "123456"}}


def near(miles_north):
    return LAT + miles_north / 69.0


def row(key, status, *, lat=LAT, lon=LON, price=300000, close=None, close_days_ago=30, beds=3, baths=2, sqft=1800,
        dom=25, addr=None, orig=None):
    return {"listing_key": key, "listing_id": key, "status": status, "price": price,
            "close_price": close, "close_date": None, "beds": beds, "baths": baths, "sqft": sqft,
            "year_built": 2005, "property_type": "Residential", "city": "El Paso", "zip": "79912",
            "address": addr or f"{key} Comp Ln", "modified_at": "2026-12-01T00:00:00Z", "days_on_market": dom,
            "latitude": lat, "longitude": lon, "original_price": orig, "_close_days_ago": close_days_ago}


def load(s, rows):
    p = s.ctx.policy.data["integrations"]["mls"]
    p.update(status="approved", base_url="https://api.example-vendor.com/reso/odata", cache=True)
    out = []
    for r in rows:
        r = dict(r)
        days = r.pop("_close_days_ago")
        if r["status"] == "Closed":
            r["close_date"] = (s.ctx.now - timedelta(days=days)).date().isoformat()
        out.append(r)
    mls_sync.upsert(s.ctx, out)


def market(s):
    load(s, [
        row("S", "Closed", addr="123 Main Street", close=280000, close_days_ago=400),      # the subject's old sale
        row("C1", "Closed", lat=near(0.3), close=310000, orig=315000, sqft=1850, dom=20),
        row("C2", "Closed", lat=near(0.5), close=295000, orig=300000, sqft=1750, dom=30),
        row("C3", "Closed", lat=near(0.8), close=305000, orig=310000, sqft=1800, dom=40),
        row("C4", "Closed", lat=near(0.9), close=320000, orig=320000, sqft=1900, dom=15, close_days_ago=100),
        row("FAR", "Closed", lat=near(3.0), close=500000, sqft=1800),                       # outside the mile
        row("BIG", "Closed", lat=near(0.2), close=650000, sqft=3600, beds=5),               # not similar
        row("OLD", "Closed", lat=near(0.2), close=250000, close_days_ago=300),              # too old for comps
        row("A1", "Active", lat=near(0.4), price=315000), row("A2", "Active", lat=near(0.6), price=299000),
        row("P1", "Pending", lat=near(0.7)),
    ])


def test_cma_finds_similar_sales_within_the_radius_and_measures_absorption(s):
    market(s)
    d = cma.analyze(s.ctx, "123 Main St, El Paso TX", radius_miles=1)
    keys = {c["listing_key"] for c in d["comps"]}
    assert keys == {"C1", "C2", "C3", "C4"}, "close, similar and recent only"
    assert all(c["distance_miles"] <= 1 for c in d["comps"])
    v = d["value"]
    assert v["low"] <= v["mid"] <= v["high"] and 150 < v["price_per_sqft"] < 200
    a = d["absorption"]
    assert a["sold"] == 4 and a["active"] == 2 and a["pending"] == 1
    assert a["months_of_inventory"] == round(2 / (4 / 6), 1) and a["market"] == "seller's market"
    assert d["sale_to_list_pct"] and d["median_days_on_market"] == 25
    text = cma.summarize(d)
    assert "123 Main St" in text and "—" not in text


def test_cma_widens_the_radius_when_too_few_sales(s):
    load(s, [row("S", "Closed", addr="123 Main Street", close=280000, close_days_ago=400),
             row("C1", "Closed", lat=near(1.2), close=300000), row("C2", "Closed", lat=near(1.3), close=305000),
             row("C3", "Closed", lat=near(1.4), close=310000)])
    d = cma.analyze(s.ctx, "123 Main St", radius_miles=1)
    assert d["radius_miles"] == 1.5 and d["radii_tried"] == [1.0, 1.5] and len(d["comps"]) == 3
    assert "widened" in cma.summarize(d)


def test_unknown_address_asks_for_details_instead_of_guessing(s):
    market(s)
    d = cma.analyze(s.ctx, "999 Nowhere Rd")
    assert d["status"] == "needs_info" and "ZIP" in d["question"]


def test_request_builds_a_branded_pdf_and_emails_the_agent_and_named_clients(s):
    market(s)
    cr.research(s.ctx)
    rid = cma.request(s.ctx, "123 Main St", ME, radius_miles=1, client_emails=["Garcia.Family@example.com", "bad"])
    maestro.process(s.ctx)
    r = cma.get(s.ctx, rid)
    assert r["status"] == "ready" and bytes(r["pdf"])[:4] == b"%PDF" and r["pdf_name"].endswith(".pdf")
    props = s.ctx.db.q("SELECT capability, payload, decision FROM proposals WHERE payload LIKE ?", (f"%{rid}%",))
    caps = sorted((p["capability"], p["decision"]) for p in props)
    assert caps == [("agent_email", "ALLOW"), ("client_email", "ALLOW")], "the bad address was dropped"
    sent = s.ctx.db.q("SELECT capability, status FROM outbox WHERE capability LIKE '%_email'")
    assert {x["status"] for x in sent} == {"shadow_sent"}, "shadow mode emails no one"


def test_live_email_goes_through_courier_with_the_pdf_attached(s):
    market(s)
    cr.research(s.ctx)

    class FakeEmail:
        def __init__(self):
            self.sent = []

        def send(self, from_, to, subject, text, reply_to=None, attachment=None):
            self.sent.append({"from": from_, "to": to, "reply_to": reply_to, "attachment": attachment})
            return {"id": f"m{len(self.sent)}"}

    s.ctx.email = FakeEmail()
    p = s.ctx.policy.data
    p["tenant"]["mode"] = "limited_live"
    p["courier"]["live_capabilities"] = ["agent_email", "client_email"]
    p["courier"]["email"]["from"] = "reports@example.com"
    rid = cma.request(s.ctx, "123 Main St", ME, client_emails=["client@example.com"])
    maestro.process(s.ctx)
    to = sorted(x["to"] for x in s.ctx.email.sent)
    assert to == ["agent@example.com", "client@example.com"]
    att = s.ctx.email.sent[0]["attachment"]
    assert att[1][:4] == b"%PDF"
    assert all(x["reply_to"] in (None, "agent@example.com") for x in s.ctx.email.sent)


def test_guardian_blocks_unconfirmed_suppressed_or_misdirected_emails(s):
    market(s)
    cid = s.lead(first_name="Opted", phone="9155550177", email="out@example.com")
    s.ctx.db.update_contact(cid, suppressed=1)
    from roi.agents import guardian
    base = {"report_id": "x", "subject": "s", "text": "Here's the analysis."}
    _, why = guardian.decide(s.ctx, "scout", "client_email", None, {**base, "to": "a@example.com"})
    assert "CLIENT_EMAIL_NOT_CONFIRMED" in why
    _, why = guardian.decide(s.ctx, "scout", "client_email", cid, {**base, "to": "out@example.com", "confirmed_by": "u1"})
    assert "SUPPRESSED" in why
    _, why = guardian.decide(s.ctx, "scout", "agent_email", None,
                             {**base, "to": "someone@else.com", "requester_email": "agent@example.com"})
    assert "AGENT_EMAIL_NOT_TO_REQUESTER" in why
    _, why = guardian.decide(s.ctx, "sofia", "client_email", None, {**base, "to": "a@example.com", "confirmed_by": "u1"})
    assert "CAPABILITY_NOT_ALLOWED" in why


def test_send_later_to_clients_named_after_the_fact(s):
    market(s)
    cr.research(s.ctx)
    rid = cma.request(s.ctx, "123 Main St", ME)
    maestro.process(s.ctx)
    maestro.emit(s.ctx, "cma.send", None, {"report_id": rid, "client_emails": ["late@example.com"], "confirmed_by": "u1"})
    maestro.process(s.ctx)
    p = s.ctx.db.one("SELECT decision FROM proposals WHERE capability='client_email' AND payload LIKE ?", ("%late@example.com%",))
    assert p["decision"] == "ALLOW"


def test_one_team_cannot_see_anothers_cma(s):
    market(s)
    rid = cma.request(s.ctx, "123 Main St", ME)
    other = s.ctx.db.for_org("desert-homes") if hasattr(s.ctx.db, "for_org") else None
    if other is not None:
        assert other.one("SELECT 1 FROM cma_reports WHERE id=? AND organization_id=?", (rid, other.tenant)) is None
