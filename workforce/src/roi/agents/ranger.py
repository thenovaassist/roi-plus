"""Ranger: builds a scored review queue of possible sellers from approved sources. It never contacts anyone."""
from __future__ import annotations

import re

from .. import work
from ..util import parse


def norm_address(a: str | None) -> str:
    a = re.sub(r"[^a-z0-9 ]", "", (a or "").lower())
    for long, short in (("street", "st"), ("avenue", "ave"), ("drive", "dr"), ("road", "rd"), ("boulevard", "blvd"),
                        ("lane", "ln"), ("court", "ct"), ("place", "pl")):
        a = re.sub(rf"\b{long}\b", short, a)
    return re.sub(r"\s+", " ", a).strip()


def _mls_records(ctx) -> list[dict]:
    st = ctx.policy.get("ranger.statuses_to_review", [])
    if not st:
        return []
    rows = ctx.db.q("SELECT * FROM mls_listings WHERE organization_id=? AND status IN (%s)" % ",".join("?" * len(st)),
                    (ctx.db.tenant, *st))
    return [{"address": r["address"], "signal": (r["status"] or "").lower(), "source": "mls", "seen_at": r["modified_at"],
             "listing_key": r["listing_key"], "status": r["status"], "verified": True} for r in rows]


def scan(ctx, records: list[dict] | None = None) -> dict:
    """records: extra rows from an approved source: {address, signal, source, seen_at, flags, fit, verified}."""
    p = ctx.policy
    approved, sens = set(p.get("ranger.approved_sources", [])), [s.lower() for s in p.get("ranger.sensitive_flags", [])]
    w, fresh_days, held = p.get("ranger.weights", {}), p.get("ranger.freshness_days", 30), p.get("ranger.held_statuses", [])
    queue, skipped, seen = [], [], set()
    for r in _mls_records(ctx) + list(records or []):
        key = norm_address(r.get("address"))
        if not key:
            skipped.append({"reason": "MISSING_ADDRESS", "source": r.get("source")})
            continue
        if r.get("source") not in approved:
            skipped.append({"reason": "SOURCE_NOT_APPROVED", "source": r.get("source"), "address": key})
            continue
        if key in seen:
            skipped.append({"reason": "DUPLICATE", "address": key})
            continue
        seen.add(key)
        text = " ".join([str(r.get("signal") or "")] + [str(f) for f in (r.get("flags") or [])]).lower()
        reasons, status = [], "needs_review"
        if any(s in text for s in sens):
            # A life event is never ranked, scored or used to personalize. A person decides what, if anything, happens.
            item = work.file(ctx, "ranger", "prospect", {"address": r.get("address"), "source": r.get("source"),
                             "signal": "sensitive", "score": None}, "held", ["SENSITIVE_MANUAL_REVIEW"], subject=key,
                             dedupe=f"prospect:{key}")
            queue.append(item)
            continue
        seen_at = parse(r.get("seen_at")) if isinstance(r.get("seen_at"), str) else r.get("seen_at")
        age = (ctx.now - seen_at).days if seen_at else None
        freshness = 0 if age is None else max(0.0, 1 - age / fresh_days)
        if age is None or age > fresh_days:
            reasons.append("STALE_RECORD")
        fit = min(max(float(r.get("fit") or 0), 0), 1)
        verifiable = 1.0 if r.get("verified") else 0.0
        if not r.get("verified"):
            reasons.append("UNVERIFIED_DERIVED_FIELD")
        score = round(w.get("freshness", 0) * freshness + w.get("fit", 0) * fit + w.get("verifiable", 0) * verifiable, 1)
        if r.get("status") in held:
            status, _ = "held", reasons.append("POSSIBLY_REPRESENTED")
        item = work.file(ctx, "ranger", "prospect", {
            "address": r.get("address"), "signal": r.get("signal"), "source": r.get("source"), "listing_key": r.get("listing_key"),
            "seen_at": str(r.get("seen_at") or ""), "score": score, "confidence": "verified" if r.get("verified") else "lead_to_verify",
            "eligibility": "not_checked: Outreach and the compliance gate decide"}, status, reasons, subject=key,
            dedupe=f"prospect:{key}")
        queue.append(item)
    ranked = sorted([q for q in queue if q["payload"].get("score") is not None], key=lambda q: -q["payload"]["score"])
    ctx.say("ranger", f"Area scan: {len(ranked)} ranked, {len(queue) - len(ranked)} held for manual review, {len(skipped)} skipped")
    return {"ranked": ranked, "manual_review": [q for q in queue if q["payload"].get("score") is None], "skipped": skipped}
