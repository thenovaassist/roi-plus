"""07 Scout: up to 5 explainable matches from an authorized feed.

Where listings come from is Census's route, not Scout's guess:
  mls_feed  the brokerage's licensed RESO Web API feed, read from the team's synced copy (roi/mls/sync.py)
  none      no approved feed: v0.1 test file tenants/<tenant>/listings.json if present, else no matches
Test file shape:
[{"id": "...", "price": 299000, "beds": 3, "zip": "79928", "type": "single_family", "status": "active",
  "sqft": 1650, "new_construction": true, "updated_at": "2026-12-02T15:00:00Z"}]
Never ranks by demographics, crime, schools or any protected-class proxy.
"""
from __future__ import annotations

import json

from ..config import tenant_dir
from ..util import iso, minutes_between, parse


def feed(ctx) -> list[dict]:
    from .census_research import route
    if route(ctx, "listings")["via"] == "mls_feed":
        from ..mls.sync import search
        rows = search(ctx, {"statuses": ["Active"]}, limit=int(ctx.policy.get("scout.feed_limit", 500)))
        return [{"id": r["listing_key"], "price": float(r["price"] or 0), "beds": float(r["beds"] or 0),
                 "zip": r["zip"], "type": r["property_type"], "status": "active", "sqft": r["sqft"],
                 "address": r["address"], "updated_at": r["synced_at"] if isinstance(r["synced_at"], str) else iso(r["synced_at"])}
                for r in rows]
    f = tenant_dir(ctx.policy.tenant) / "listings.json"
    return json.loads(f.read_text()) if f.exists() else []


def comps(ctx, zip_code: str, beds: int | None = None, days: int | None = None) -> list[dict]:
    """Closed sales near a home for a CMA, from the licensed feed's copy. Empty without an approved feed."""
    from datetime import timedelta
    from .census_research import route
    if route(ctx, "listings")["via"] != "mls_feed":
        return []
    from ..mls.sync import search
    since = iso(ctx.now - timedelta(days=int(days or ctx.policy.get("scout.comps_days", 180))))
    return search(ctx, {"statuses": ["Closed"], "zips": [zip_code], "min_beds": beds, "closed_since": since})


def matches(ctx, contact_id: str) -> list[dict]:
    p = ctx.policy
    f = ctx.db.facts(contact_id)
    val = lambda k: json.loads(f[k]["value"]) if k in f else None
    max_price, min_beds, areas = val("max_price"), val("min_beds"), val("areas")
    if not (max_price and (areas or min_beds)):
        return []  # criteria not complete enough (H-06)
    out = []
    for l in feed(ctx):
        if l.get("status") != "active":
            continue
        if minutes_between(parse(l["updated_at"]), ctx.now) > p.get("scout.status_recheck_before_send_minutes", 60) * 24:
            continue  # stale snapshot
        if l["price"] > max_price:
            continue
        if min_beds and l.get("beds", 0) < min_beds:
            continue
        if areas and l.get("zip") not in areas:
            continue
        score, reasons = 70, ["under max price"]
        if min_beds and l.get("beds") == min_beds:
            score += 10; reasons.append(f"{min_beds} bed")
        if areas:
            score += 10; reasons.append(f"in {l['zip']}")
        if l.get("new_construction"):
            score += 5; reasons.append("new construction")
        if score >= p.get("scout.min_fit_score", 70):
            out.append({"listing_id": l["id"], "fit_score": min(score, 100), "reasons": reasons})
    return sorted(out, key=lambda m: -m["fit_score"])[: p.get("scout.max_matches", 5)]
