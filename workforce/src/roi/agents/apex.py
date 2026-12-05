"""Apex: the ad campaign brief. One objective, a spend ceiling a person set, and the math shown. Never launches."""
from __future__ import annotations

from .. import work
from . import critic

OBJECTIVES = ("seller_leads", "buyer_leads", "listing_promotion", "brand_awareness")


def plan(ctx, objective: str, channel: str, offer: str, geography: str, ceiling_usd: float | None = None,
         allowed_cost_per_closing: float | None = None, lead_to_close_rate: float | None = None, closed_sample: int = 0) -> dict:
    p = ctx.policy
    reasons, assumptions = [], []
    ch = (p.get("ads.channels") or {}).get(channel)
    if objective not in OBJECTIVES:
        reasons.append("UNKNOWN_OBJECTIVE")
    if not ch:
        reasons.append("UNKNOWN_CHANNEL")
    ceiling = ceiling_usd if ceiling_usd is not None else p.get("ads.monthly_budget_usd")
    if not ceiling or ceiling <= 0:
        reasons.append("NO_BUDGET_CEILING")          # an owner supplies the ceiling; Apex never invents one
    owner = p.get("ads.budget_owner")
    if not owner:
        reasons.append("NO_BUDGET_OWNER")
    if any(r in reasons for r in ("UNKNOWN_OBJECTIVE", "UNKNOWN_CHANNEL", "NO_BUDGET_CEILING")):
        return work.file(ctx, "apex", "campaign_brief", {"objective": objective, "channel": channel, "offer": offer},
                         "blocked", reasons)
    cpl = p.get("ads.cpl_ceiling_usd")
    if allowed_cost_per_closing and lead_to_close_rate:
        cpl = round(allowed_cost_per_closing * lead_to_close_rate, 2)
        basis = "team_record" if closed_sample >= p.get("ads.min_sample_for_rate", 30) else "assumption"
        assumptions.append({"what": "lead_to_close_rate", "value": lead_to_close_rate, "basis": basis, "sample": closed_sample})
        if basis == "assumption":
            reasons.append("RATE_NOT_SUPPORTED_BY_SAMPLE")
    if cpl is None:
        reasons.append("NO_CPL_CEILING")             # unknown baseline: a capped learning test, decided by the owner
    test = round(ceiling * p.get("ads.test_share_pct", 20) / 100, 2)
    targeting = {"special_ad_category": p.get("critic.special_ad_category", "HOUSING"), "geography": geography}
    c = critic.check(ctx, offer, targeting, kind="ad")
    if c["verdict"] != "pass":
        reasons.append("CRITIC_" + c["verdict"].upper())
    if not ch.get("active"):
        reasons.append("CHANNEL_NOT_ACTIVE_PLANNING_ONLY")
    return work.file(ctx, "apex", "campaign_brief", {
        "objective": objective, "channel": channel, "offer": offer, "targeting": targeting, "spend_ceiling_usd": ceiling,
        "split": {"tests_usd": test, "proven_usd": round(ceiling - test, 2)} if cpl is not None else {"learning_test_usd": test},
        "cpl_ceiling_usd": cpl, "assumptions": assumptions, "critic": c,
        "tracking": ["qualified leads", "appointments held", "spend"], "approver": owner}, "needs_review", reasons,
        owner=owner)
