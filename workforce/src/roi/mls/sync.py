"""Scout's MLS sync: keeps the team's copy of its licensed feed fresh, so Scout, Booker's CMA comps and
Jarvis's MLS search read the database instead of calling the MLS on every question.

Runs only when Census's route says listings come from the MLS feed AND the license allows a copy
(integrations.mls.cache). Pulls only records changed since the last one it holds. Read-only on the MLS side.
"""
from __future__ import annotations

from datetime import timedelta

from ..util import iso, parse
from . import MLSError, build_filter, connect, normalize

COLS = ["listing_id", "status", "price", "close_price", "close_date", "beds", "baths", "sqft", "year_built",
        "property_type", "city", "zip", "address", "modified_at", "days_on_market", "latitude", "longitude",
        "original_price"]


def _client(ctx):
    return getattr(ctx, "mls", None) or connect(ctx.policy, ctx.vault)


def enabled(ctx) -> bool:
    from ..agents.census_research import route
    return route(ctx, "listings")["via"] == "mls_feed" and bool(ctx.policy.get("integrations.mls.cache"))


def upsert(ctx, rows: list[dict]) -> int:
    n = 0
    for r in rows:
        if not r.get("listing_key"):
            continue
        vals = [r.get(c) for c in COLS]
        ctx.db.x(f"INSERT INTO mls_listings(organization_id,listing_key,{','.join(COLS)},synced_at) "
                 f"VALUES(?,?,{','.join('?' * len(COLS))},?) "
                 f"ON CONFLICT(organization_id,listing_key) DO UPDATE SET "
                 + ",".join(f"{c}=excluded.{c}" for c in COLS) + ",synced_at=excluded.synced_at",
                 (ctx.db.tenant, r["listing_key"], *vals, iso(ctx.now)))
        n += 1
    return n


def sync(ctx) -> dict:
    p = ctx.policy
    client = _client(ctx)
    if not client:
        return {"skipped": "no approved MLS feed"}
    last = ctx.db.one("SELECT MAX(modified_at) AS m FROM mls_listings WHERE organization_id=?", (ctx.db.tenant,))
    since = (last["m"] if isinstance(last["m"], str) else iso(last["m"])) if last and last["m"] else iso(ctx.now - timedelta(days=int(p.get("integrations.mls.first_sync_days", 365))))
    crit = {"statuses": p.get("integrations.mls.sync_statuses") or ["Active", "Pending", "Closed"], "modified_since": since}
    try:
        recs = client.query(build_filter(crit), top=int(p.get("integrations.mls.page_size", 200)),
                            orderby="ModificationTimestamp asc", max_pages=int(p.get("integrations.mls.max_pages_per_run", 10)))
    except MLSError as e:
        ctx.say("scout", f"MLS sync failed: {e}")
        ctx.db.audit(ctx.now, "scout", "MLS_SYNC_FAILED", error=str(e))
        return {"error": str(e)}
    n = upsert(ctx, [normalize(r) for r in recs])
    ctx.db.audit(ctx.now, "scout", "MLS_SYNC", records=n, since=since)
    return {"records": n, "since": since}


def due(ctx) -> bool:
    r = ctx.db.one("SELECT at FROM audit WHERE organization_id=? AND action IN ('MLS_SYNC','MLS_SYNC_FAILED') "
                   "ORDER BY id DESC LIMIT 1", (ctx.db.tenant,))
    if not r:
        return True
    return parse(r["at"]) <= ctx.now - timedelta(minutes=int(ctx.policy.get("integrations.mls.sync_minutes", 15)))


def tick(ctx):
    if enabled(ctx) and due(ctx):
        sync(ctx)


def search(ctx, c: dict, limit: int | None = None) -> list[dict]:
    """Search the team's copy. c: statuses, min/max_price, min_beds, min_baths, cities, zips, property_type."""
    where, args = ["organization_id=?"], [ctx.db.tenant]
    st = c.get("statuses") or ["Active"]
    where.append("status IN (" + ",".join("?" * len(st)) + ")"); args += st
    for key, col, op in (("min_price", "price", ">="), ("max_price", "price", "<="), ("min_beds", "beds", ">="),
                         ("min_baths", "baths", ">=")):
        if c.get(key) is not None:
            where.append(f"{col} {op} ?"); args.append(c[key])
    for key, col in (("cities", "city"), ("zips", "zip")):
        if c.get(key):
            where.append(f"{col} IN (" + ",".join("?" * len(c[key])) + ")"); args += list(c[key])
    if c.get("property_type"):
        where.append("property_type = ?"); args.append(c["property_type"])
    if c.get("closed_since"):
        where.append("close_date >= ?"); args.append(c["closed_since"][:10])
    lim = int(limit or ctx.policy.get("integrations.mls.search_limit", 10))
    order = "close_date DESC" if st == ["Closed"] else "modified_at DESC"
    return ctx.db.q(f"SELECT * FROM mls_listings WHERE {' AND '.join(where)} ORDER BY {order} LIMIT {lim}", tuple(args))
