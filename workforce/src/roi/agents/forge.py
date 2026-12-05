"""Forge: three ad concepts from an Apex brief. Every concept and its targeting goes through Critic."""
from __future__ import annotations

from .. import work
from . import critic

ANGLES = {
    "home_tour": ("See inside a current {market} home", "Take the video tour from {team}, then ask for the details."),
    "buying_checklist": ("Before you book a showing in {market}", "A short checklist from {team} of what to look at first. Ask for a copy."),
    "seller_pricing_review": ("Thinking about selling in {market}?", "Request a pricing review from {team} based on nearby closed sales."),
}


def concepts(ctx, brief_id: str) -> dict:
    brief = work.get(ctx, brief_id)
    if not brief or brief["kind"] != "campaign_brief":
        raise KeyError(brief_id)
    if brief["status"] == "blocked":
        return work.file(ctx, "forge", "ad_creative", {"brief_id": brief_id}, "blocked", ["BRIEF_BLOCKED"], subject=brief_id)
    p, out, reasons = ctx.policy, [], []
    fill = {"market": p.get("tenant.market", "your area").split(",")[0], "team": p.get("tenant.team_name", "")}
    targeting = brief["payload"]["targeting"]
    for key, (head, body) in ANGLES.items():
        head, body = head.format(**fill), body.format(**fill)
        body = work.draft(ctx, "forge", "Rewrite this housing ad copy in the team's brand voice. Keep the team name. No "
                          "guarantees, no hype, no em dashes, nothing about who should live there.", body, body)
        c = critic.check(ctx, f"{head}. {body}", targeting, kind="ad")
        out.append({"concept": key, "headline": head, "copy": body, "visual": key.replace("_", " "),
                    "critic": c["verdict"], "flags": [f["code"] for f in c["flags"]]})
        if c["verdict"] != "pass":
            reasons.append(f"CRITIC_{c['verdict'].upper()}:{key}")
    return work.file(ctx, "forge", "ad_creative", {"brief_id": brief_id, "concepts": out, "targeting": targeting},
                     "draft" if reasons else "needs_review", reasons, subject=brief_id, dedupe=f"creative:{brief_id}")
