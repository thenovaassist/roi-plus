"""The brokerage's licensed MLS feed: read-only RESO client, Scout's sync and search, Roy's setup."""
import io
import json
import urllib.error
from datetime import timedelta

import pytest

from roi import roy
from roi.agents import census_research as cr, scout
from roi.mls import RESO, MLSError, build_filter, normalize
from roi.mls import sync as mls_sync


def rec(key, status="Active", price=289000, beds=3, zip_="79928", mod="2026-12-01T10:00:00Z", **kw):
    return {"ListingKey": key, "ListingId": f"M{key}", "StandardStatus": status, "ListPrice": price,
            "BedroomsTotal": beds, "BathroomsTotalInteger": 2, "LivingArea": 1650, "PropertyType": "Residential",
            "City": "El Paso", "PostalCode": zip_, "UnparsedAddress": f"{key} Test St", "ModificationTimestamp": mod, **kw}


class FakeMLS:
    """Speaks the RESO client's interface; records every query (filters only, no token)."""
    def __init__(self, records):
        self.records, self.queries = records, []

    def query(self, filter_="", top=50, orderby=None, max_pages=1, select=None):
        self.queries.append(filter_)
        return list(self.records)

    def probe(self):
        return {"ok": True, "detail": "read ok"}


class StubVault:
    def names(self):
        return ["MLS_FEED_TOKEN"]

    def get(self, name, requester):
        return "tok"


def _feed(s, records, cache=True):
    m = s.ctx.policy.data["integrations"]["mls"]
    m.update(status="approved", provider="bridge", base_url="https://api.example-vendor.com/reso/odata",
             cache=cache, approved_uses=["buyer_matching", "cma", "agent_search"])
    s.ctx.vault, s.ctx.mls = StubVault(), FakeMLS(records)
    cr.research(s.ctx)
    return s.ctx.mls


def test_filter_uses_reso_field_names_and_escapes_quotes():
    f = build_filter({"statuses": ["Active", "Pending"], "max_price": 300000, "min_beds": 3, "cities": ["O'Hare"],
                      "zips": ["79928"], "modified_since": "2026-12-01T00:00:00Z"})
    assert "(StandardStatus eq 'Active' or StandardStatus eq 'Pending')" in f
    assert "ListPrice le 300000" in f and "BedroomsTotal ge 3" in f and "PostalCode eq '79928'" in f
    assert "City eq 'O''Hare'" in f and "ModificationTimestamp gt 2026-12-01T00:00:00Z" in f


def test_normalize_maps_a_reso_record():
    n = normalize(rec("1", price=300000, ClosePrice=295000, CloseDate="2026-11-01"))
    assert n["listing_key"] == "1" and n["price"] == 300000 and n["close_price"] == 295000 and n["zip"] == "79928"


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_client_only_reads_and_never_leaks_the_token():
    seen = []

    def opener(req, timeout=30):
        seen.append(req)
        if len(seen) == 1:
            return _Resp(json.dumps({"value": [rec("1")], "@odata.nextLink": "https://x.test/Property?page=2"}).encode())
        raise urllib.error.HTTPError(req.full_url, 401, "no", {}, io.BytesIO(b"bad token secret-token-123"))

    c = RESO("https://x.test", "secret-token-123", opener=opener)
    with pytest.raises(MLSError) as e:
        c.query("", max_pages=2)
    assert all(r.get_method() == "GET" for r in seen), "read-only"
    assert "secret-token-123" not in str(e.value) and "secret-token-123" not in seen[0].full_url
    assert e.value.status == 401


def test_client_requires_a_feed_url_and_token():
    with pytest.raises(MLSError):
        RESO("", "tok")
    with pytest.raises(MLSError):
        RESO("https://x.test", "")


def test_sync_copies_the_feed_once_and_updates_in_place(s):
    mls = _feed(s, [rec("1"), rec("2", price=410000), rec("3", status="Closed", ClosePrice=280000, CloseDate="2026-11-20")])
    assert mls_sync.sync(s.ctx)["records"] == 3
    mls.records = [rec("2", price=399000, mod="2026-12-03T10:00:00Z")]
    s.clock.advance(minutes=20)
    mls_sync.sync(s.ctx)
    rows = s.ctx.db.q("SELECT listing_key, price FROM mls_listings ORDER BY listing_key")
    assert len(rows) == 3 and float(rows[1]["price"]) == 399000, "a re-sent listing updates, never duplicates"
    assert "ModificationTimestamp gt 2026-12-01" in mls.queries[-1], "second pass asks only for changes"


def test_sync_stays_off_without_a_license_to_keep_a_copy(s):
    _feed(s, [rec("1")], cache=False)
    mls_sync.tick(s.ctx)
    assert s.ctx.db.one("SELECT COUNT(*) AS n FROM mls_listings")["n"] == 0


def test_sync_stays_off_without_an_approved_feed(s):
    mls_sync.tick(s.ctx)
    assert s.ctx.db.one("SELECT COUNT(*) AS n FROM mls_listings")["n"] == 0


def test_search_and_comps_read_the_teams_copy_only(s):
    _feed(s, [rec("1", price=250000), rec("2", price=410000, beds=4), rec("3", status="Pending"),
              rec("4", status="Closed", price=270000, ClosePrice=265000, CloseDate="2026-11-20")])
    mls_sync.sync(s.ctx)
    hits = mls_sync.search(s.ctx, {"max_price": 300000})
    assert [h["listing_key"] for h in hits] == ["1"], "active only by default, under the price"
    assert [h["listing_key"] for h in mls_sync.search(s.ctx, {"min_beds": 4})] == ["2"]
    comps = scout.comps(s.ctx, "79928", days=60)
    assert [c["listing_key"] for c in comps] == ["4"]
    other = s.ctx.db.q("SELECT 1 FROM mls_listings WHERE organization_id != ?", (s.ctx.db.tenant,))
    assert other == []


def test_scout_matches_from_the_licensed_feed(s):
    _feed(s, [rec("10", price=280000, beds=3, zip_="79928"), rec("11", price=500000, beds=3, zip_="79928")])
    mls_sync.sync(s.ctx)
    cid = s.lead(first_name="Rosa", phone="9155550188")
    for k, v in (("max_price", 300000), ("min_beds", 3), ("areas", ["79928"])):
        s.ctx.db.set_fact(s.ctx.now, cid, k, v, "verified", "test")
    ids = [m["listing_id"] for m in scout.matches(s.ctx, cid)]
    assert ids == ["10"]


def test_roy_records_mls_settings_without_secrets(tmp_path, monkeypatch):
    monkeypatch.setenv("ROI_HOME", str(tmp_path))
    out = roy.set_mls("demo-team", {"provider": "bridge", "feed_type": "broker_back_office",
                                    "base_url": "https://api.example-vendor.com/reso/odata", "status": "approved",
                                    "approved_uses": "buyer_matching, cma", "cache": "y"})
    assert out["status"] == "approved" and out["approved_uses"] == ["buyer_matching", "cma"] and out["cache"] is True
    text = (tmp_path / "demo-team" / "policy.yaml").read_text()
    assert "token" not in text.lower()
    with pytest.raises(ValueError):
        roy.set_mls("demo-team", {"base_url": "http://insecure.example.com"})
    with pytest.raises(ValueError):
        roy.set_mls("demo-team", {"status": "maybe"})


def test_roy_interview_records_mls_status_and_warns_without_a_feed():
    a = roy.interview({"team_name": "Desert Homes"})
    tenant, policy, roster, notes = roy.build(a)
    assert policy["integrations"]["mls"]["status"] == "not_requested"
    assert any("Never use an agent's MLS login" in n for n in notes)
