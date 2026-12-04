"""07 Scout: up to 5 explainable matches from an authorized feed.

v0.1 reads tenants/<tenant>/listings.json (the MLS / FlexMLS adapter comes next):
[{"id": "...", "price": 299000, "beds": 3, "zip": "79928", "type": "single_family", "status": "active",
  "sqft": 1650, "new_construction": true, "updated_at": "2026-12-02T15:00:00Z"}]
Never ranks by demographics, crime, schools or any protected-class proxy.
"""
from __future__ import annotations

import json

from ..config import tenant_dir
from ..util import minutes_between, parse


def feed(ctx) -> list[dict]:
    f = tenant_dir(ctx.policy.tenant) / "listings.json"
    return json.loads(f.read_text()) if f.exists() else []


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
