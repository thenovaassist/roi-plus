"""Spend: ad pacing against the approved budget. It flags and proposes; a pause or increase is the budget owner's."""
from __future__ import annotations

from .. import work


def pace(ctx, channel: str, envelope_usd: float | None, spent_usd: float, period_days: int, day: int,
         tracking_ok: bool = True, billed_usd: float | None = None) -> dict:
    p = ctx.policy
    env = envelope_usd if envelope_usd is not None else p.get("ads.monthly_budget_usd")
    if not env or env <= 0 or period_days <= 0:
        return {"status": "blocked", "reason_codes": ["NO_APPROVED_ENVELOPE"]}
    tol = p.get("ads.pacing_tolerance_pct", 15) / 100
    expected = env * min(max(day, 0), period_days) / period_days
    flags = []
    if spent_usd > env:
        flags.append("BUDGET_BREACH")
    elif expected and spent_usd > expected * (1 + tol):
        flags.append("AHEAD_OF_PACE")
    elif expected and spent_usd < expected * (1 - tol):
        flags.append("BEHIND_PACE")
    if not tracking_ok:
        flags.append("TRACKING_BROKEN")
    if billed_usd is not None and abs(billed_usd - spent_usd) > 0.01 * max(env, 1):
        flags.append("BILLING_MISMATCH")
    recommend = "pause" if {"BUDGET_BREACH", "TRACKING_BROKEN"} & set(flags) else "hold"
    out = {"status": "ready", "channel": channel, "envelope_usd": env, "spent_usd": spent_usd, "expected_usd": round(expected, 2),
           "flags": flags, "recommendation": recommend, "attribution_lag_days": p.get("ads.attribution_lag_days"),
           "executed": False}
    if recommend == "pause" or "BILLING_MISMATCH" in flags:
        # Proposed, never executed here: a spend change needs the budget owner and Guardian.
        item = work.file(ctx, "spend", "spend_change", {**out, "requested_change": recommend}, "needs_review", flags,
                         subject=channel, owner=p.get("ads.budget_owner"), dedupe=f"spend:{channel}:{recommend}")
        out["item_id"] = item["id"]
    ctx.db.audit(ctx.now, "spend", "PACING", None, None, channel=channel, flags=flags, recommendation=recommend)
    return out


def approve_change(ctx, item_id: str, by: str) -> dict:
    owner = ctx.policy.get("ads.budget_owner")
    return work.review(ctx, item_id, True, by, allowed=[owner] if owner else [])
