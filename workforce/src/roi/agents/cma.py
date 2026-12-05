"""Scout's CMA on request: "I have a listing appointment at 123 Main St, pull a CMA and absorption rate for
similar homes within a mile."

Flow (apps and agents talk only through the database):
  Jarvis -> workforce.request_cma() -> cma_reports row + 'cma.requested' event
  -> a worker builds it here from the brokerage's licensed MLS copy (never the MLS site, never a member login)
  -> branded PDF stored on the report -> proposals to Guardian: email the agent, and the clients the agent named
  -> Courier sends what Guardian allows (shadow mode records it instead)

The numbers are a pricing tool for the agent, not an appraisal, and never go to a client as advice.
Every threshold comes from config (cma.*).
"""
from __future__ import annotations

import math
import re
from datetime import timedelta
from statistics import median

from ..util import dumps, iso, loads, new_id, parse

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# ---------------------------------------------------------------- requests
def request(ctx, address: str, requester: dict, specs: dict | None = None, radius_miles: float | None = None,
            email_me: bool = True, client_emails: list[str] | None = None) -> str:
    """What workforce.request_cma() does in Postgres, for the CLI and tests."""
    rid = new_id("cma")
    clients = [e.strip().lower() for e in (client_emails or []) if EMAIL.match(e.strip())]
    req = {"specs": specs or {}, "radius_miles": radius_miles, "email_me": email_me, "client_emails": clients,
           "requester": requester, "confirmed_by": requester.get("id") if clients else None}
    ctx.db.x("INSERT INTO cma_reports(id,organization_id,requested_by,requested_at,address,request,status) "
             "VALUES(?,?,?,?,?,?,?)", (rid, ctx.db.tenant, requester.get("id"), iso(ctx.now), address.strip(), dumps(req), "requested"))
    from . import maestro
    maestro.emit(ctx, "cma.requested", None, {"report_id": rid})
    return rid


def get(ctx, rid: str) -> dict | None:
    r = ctx.db.one("SELECT * FROM cma_reports WHERE id=? AND organization_id=?", (rid, ctx.db.tenant))
    if not r:
        return None
    r = dict(r)
    r["request"], r["data"] = loads(r["request"]) or {}, loads(r["data"]) or {}
    return r


# ---------------------------------------------------------------- geometry and matching
def miles(lat1, lon1, lat2, lon2) -> float:
    r = 3958.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _norm_addr(a: str) -> str:
    a = (a or "").lower()
    a = re.sub(r"[.,#]", " ", a)
    for long, short in (("street", "st"), ("avenue", "ave"), ("drive", "dr"), ("road", "rd"), ("lane", "ln"),
                        ("court", "ct"), ("boulevard", "blvd"), ("place", "pl"), ("circle", "cir")):
        a = re.sub(rf"\b{long}\b", short, a)
    return " ".join(a.split())


def find_subject(ctx, address: str) -> dict | None:
    """The home itself in the MLS copy (its last listing), matched on street number and name."""
    want = _norm_addr(address)
    num = want.split(" ")[0] if want else ""
    if not num.isdigit():
        return None
    rows = ctx.db.q("SELECT * FROM mls_listings WHERE organization_id=? AND address LIKE ? ORDER BY modified_at DESC",
                    (ctx.db.tenant, f"{num} %"))
    street = " ".join(want.split(" ")[1:3])
    for r in rows:
        if street and street in _norm_addr(r["address"]):
            return dict(r)
    return None


def _f(v):
    return float(v) if v is not None else None


def _similar(s: dict, r: dict, p) -> bool:
    if s.get("property_type") and r.get("property_type") and s["property_type"] != r["property_type"]:
        return False
    if s.get("beds") and r.get("beds") is not None and abs(_f(r["beds"]) - _f(s["beds"])) > p.get("cma.beds_tolerance", 1):
        return False
    if s.get("sqft") and r.get("sqft"):
        tol = p.get("cma.sqft_tolerance_pct", 20) / 100
        if abs(_f(r["sqft"]) - _f(s["sqft"])) > tol * _f(s["sqft"]):
            return False
    return True


def _nearby(ctx, s: dict, radius: float, statuses: list[str], since: str | None = None) -> list[dict]:
    dlat = radius / 69.0
    dlon = radius / (69.0 * max(math.cos(math.radians(_f(s["latitude"]))), 0.1))
    q = ("SELECT * FROM mls_listings WHERE organization_id=? AND status IN (" + ",".join("?" * len(statuses)) + ") "
         "AND latitude BETWEEN ? AND ? AND longitude BETWEEN ? AND ?")
    args = [ctx.db.tenant, *statuses, _f(s["latitude"]) - dlat, _f(s["latitude"]) + dlat,
            _f(s["longitude"]) - dlon, _f(s["longitude"]) + dlon]
    if since:
        q += " AND close_date >= ?"
        args.append(since[:10])
    out = []
    for r in ctx.db.q(q, tuple(args)):
        r = dict(r)
        if r["listing_key"] == s.get("listing_key"):
            continue
        d = miles(_f(s["latitude"]), _f(s["longitude"]), _f(r["latitude"]), _f(r["longitude"]))
        if d <= radius:
            r["distance_miles"] = round(d, 2)
            out.append(r)
    return out


def _pct(vals: list[float], q: float) -> float:
    v = sorted(vals)
    k = (len(v) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


# ---------------------------------------------------------------- the analysis
def analyze(ctx, address: str, specs: dict | None = None, radius_miles: float | None = None) -> dict:
    p, now = ctx.policy, ctx.now
    specs = {k: v for k, v in (specs or {}).items() if v not in (None, "")}
    found = find_subject(ctx, address)
    subj = {**(found or {}), **specs}
    if not found or subj.get("latitude") is None or subj.get("longitude") is None:
        return {"status": "needs_info", "address": address,
                "question": f"I couldn't find {address} in the MLS data. What ZIP is it in, and roughly the beds and square feet?"}
    for k in ("beds", "baths", "sqft"):
        if subj.get(k) is not None:
            subj[k] = _f(subj[k])
    radius = float(radius_miles or p.get("cma.radius_miles", 1.0))
    since = iso(now - timedelta(days=int(p.get("cma.sold_within_days", 180))))
    tried, comps = [], []
    for r in [radius] + [x for x in (p.get("cma.widen_radius_miles") or []) if x > radius]:
        r = min(r, float(p.get("cma.max_radius_miles", 5)))
        tried.append(r)
        comps = [c for c in _nearby(ctx, subj, r, ["Closed"], since) if _similar(subj, c, p)]
        if len(comps) >= int(p.get("cma.min_comps", 3)):
            radius = r
            break
        radius = r

    def closeness(c):
        sq = abs(_f(c["sqft"]) - subj["sqft"]) / subj["sqft"] if c.get("sqft") and subj.get("sqft") else 0.2
        age = (now - parse(str(c["close_date"]) + "T00:00:00+00:00")).days / 180 if c.get("close_date") else 1
        return c["distance_miles"] + sq * 2 + age * 0.5
    comps = sorted(comps, key=closeness)[: int(p.get("cma.max_comps", 6))]

    ppsf = [_f(c["close_price"] or c["price"]) / _f(c["sqft"]) for c in comps if c.get("sqft") and (c.get("close_price") or c.get("price"))]
    s2l = [_f(c["close_price"]) / _f(c["original_price"] or c["price"]) for c in comps
           if c.get("close_price") and (c.get("original_price") or c.get("price"))]
    dom = [c["days_on_market"] for c in comps if c.get("days_on_market") is not None]
    value = None
    if ppsf and subj.get("sqft"):
        value = {"low": round(_pct(ppsf, 0.25) * subj["sqft"], -3), "mid": round(median(ppsf) * subj["sqft"], -3),
                 "high": round(_pct(ppsf, 0.75) * subj["sqft"], -3), "price_per_sqft": round(median(ppsf))}

    # Absorption: similar homes in the same radius
    months = int(p.get("cma.absorption_months", 6))
    sold_n = len([c for c in _nearby(ctx, subj, radius, ["Closed"], iso(now - timedelta(days=30 * months)))
                  if _similar(subj, c, p)])
    actives = sorted([c for c in _nearby(ctx, subj, radius, ["Active"]) if _similar(subj, c, p)],
                     key=lambda c: c["distance_miles"])
    pending = [c for c in _nearby(ctx, subj, radius, ["Pending"]) if _similar(subj, c, p)]
    per_month = sold_n / months
    moi = round(len(actives) / per_month, 1) if per_month else None
    th = p.get("cma.market_months_of_inventory") or {}
    market = None if moi is None else ("seller's market" if moi < th.get("sellers_below", 4)
                                       else "buyer's market" if moi > th.get("buyers_above", 6) else "balanced market")
    absorption = {"months": months, "sold": sold_n, "sold_per_month": round(per_month, 1), "active": len(actives),
                  "pending": len(pending), "months_of_inventory": moi,
                  "absorption_rate_pct": round(per_month / len(actives) * 100) if actives else None, "market": market}
    keep = ["listing_key", "address", "status", "price", "close_price", "close_date", "original_price", "beds", "baths",
            "sqft", "year_built", "days_on_market", "distance_miles"]
    clean = lambda rows: [{k: (float(v) if hasattr(v, "is_finite") else v) for k, v in r.items() if k in keep} for r in rows]
    return {"status": "ready", "address": address, "subject": {k: subj.get(k) for k in ("address", "beds", "baths", "sqft",
            "year_built", "property_type", "zip")}, "radius_miles": radius, "radii_tried": tried,
            "sold_within_days": int(p.get("cma.sold_within_days", 180)), "comps": clean(comps), "value": value,
            "sale_to_list_pct": round(median(s2l) * 100, 1) if s2l else None,
            "median_days_on_market": round(median(dom)) if dom else None, "absorption": absorption,
            "competition": clean(actives[: int(p.get("cma.active_competition_shown", 5))]),
            "as_of": iso(now), "source": "Brokerage's licensed MLS feed"}


def summarize(d: dict) -> str:
    if d["status"] != "ready":
        return d.get("question", "Needs more information.")
    a = d["absorption"]
    parts = [f"CMA for {d['address']}: {len(d['comps'])} sold comps within {d['radius_miles']:g} mile"
             f"{'' if d['radius_miles'] == 1 else 's'} in the last {d['sold_within_days']} days."]
    if len(d["radii_tried"]) > 1:
        parts.append(f"I widened the search from {d['radii_tried'][0]:g} mile to find enough sales.")
    if d["value"]:
        v = d["value"]
        parts.append(f"Suggested range ${v['low']:,.0f} to ${v['high']:,.0f}, about ${v['price_per_sqft']} a square foot.")
    if d["median_days_on_market"] is not None and d["sale_to_list_pct"]:
        parts.append(f"Similar homes sold in about {d['median_days_on_market']} days at {d['sale_to_list_pct']:g}% of list.")
    if a["months_of_inventory"] is not None:
        parts.append(f"Absorption: {a['sold_per_month']:g} sales a month against {a['active']} active, "
                     f"{a['months_of_inventory']:g} months of inventory, a {a['market']}.")
    else:
        parts.append(f"No similar sales in the last {a['months']} months, so there's no absorption rate yet.")
    return " ".join(parts)


# ---------------------------------------------------------------- build and deliver
def build(ctx, rid: str) -> dict:
    r = get(ctx, rid)
    if not r:
        raise ValueError(f"no CMA report {rid}")
    req = r["request"]
    d = analyze(ctx, r["address"], req.get("specs"), req.get("radius_miles"))
    summary = summarize(d)
    pdf, name = None, None
    if d["status"] == "ready":
        from ..reports.cma_pdf import render
        pdf = render(d, req.get("requester") or {})
        name = "CMA " + re.sub(r"[^A-Za-z0-9 ]+", "", r["address"]).strip()[:60] + ".pdf"
    ctx.db.x("UPDATE cma_reports SET status=?, data=?, summary=?, pdf=?, pdf_name=?, ready_at=? WHERE id=? AND organization_id=?",
             (d["status"], dumps(d), summary, pdf, name, iso(ctx.now), rid, ctx.db.tenant))
    ctx.db.audit(ctx.now, "scout", "CMA_BUILT", report_id=rid, status=d["status"], comps=len(d.get("comps") or []))
    ctx.say("scout", summary)
    if d["status"] == "ready":
        deliver(ctx, rid)
    return {"id": rid, **d, "summary": summary}


def deliver(ctx, rid: str, client_emails: list[str] | None = None, confirmed_by: str | None = None) -> list[dict]:
    """Email the PDF: to the agent who asked, and to the clients the agent named. All through Guardian."""
    r = get(ctx, rid)
    req, who = r["request"], (r["request"].get("requester") or {})
    subject = ctx.policy.get("cma.email_subject", "Your market analysis for {address}").format(address=r["address"])
    out = []
    if client_emails is None:
        if req.get("email_me") and who.get("email"):
            out.append(ctx.propose("scout", "agent_email", None, {
                "report_id": rid, "to": who["email"], "requester_email": who["email"], "subject": f"CMA ready: {r['address']}",
                "text": r["summary"]}))
        client_emails, confirmed_by = req.get("client_emails") or [], req.get("confirmed_by")
    sig = " ".join(x for x in (who.get("name"), (who.get("branding") or {}).get("brokerage")) if x)
    for to in client_emails:
        out.append(ctx.propose("scout", "client_email", _contact_by_email(ctx, to), {
            "report_id": rid, "to": to, "confirmed_by": confirmed_by, "reply_to": who.get("email"), "subject": subject,
            "text": f"Hi, here's the market analysis we talked about for {r['address']}. It's attached as a PDF. "
                    f"Reply here or call me with any questions.\n\n{sig}".strip()}))
    return out


def _contact_by_email(ctx, email: str):
    c = ctx.db.one("SELECT id FROM contacts WHERE organization_id=? AND lower(email)=?", (ctx.db.tenant, email.lower()))
    return c["id"] if c else None
