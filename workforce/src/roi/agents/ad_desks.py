"""Beacon (Meta), Signal (Google), Tempo (TikTok): channel campaign drafts and a launch request. Never launches.

Launching, pausing and changing spend are outside effects. They need the budget owner and go through Guardian;
no provider for them exists in Courier yet, so every desk is planning-only today."""
from __future__ import annotations

from .. import work
from . import critic


def draft(ctx, channel: str, brief_id: str, creative_id: str | None = None, targeting: dict | None = None) -> dict:
    p = ctx.policy
    ch = (p.get("ads.channels") or {}).get(channel)
    if not ch:
        return {"status": "blocked", "reason_codes": ["UNKNOWN_CHANNEL"]}
    agent, brief = ch["agent"], work.get(ctx, brief_id)
    if not brief or brief["kind"] != "campaign_brief":
        raise KeyError(brief_id)
    reasons = []
    if brief["status"] != "approved":
        reasons.append("BRIEF_NOT_APPROVED")
    creative = work.get(ctx, creative_id) if creative_id else None
    if creative_id and (not creative or creative["status"] != "approved"):
        reasons.append("CREATIVE_NOT_APPROVED")
    t = {**brief["payload"]["targeting"], **(targeting or {})}
    c = critic.check(ctx, brief["payload"]["offer"], t, kind="ad")   # creative and audience are reviewed together
    if c["verdict"] == "hold":
        return work.file(ctx, agent, "channel_campaign", {"channel": channel, "brief_id": brief_id, "targeting": t, "critic": c},
                         "held", [f["code"] for f in c["flags"]], subject=brief_id)
    if c["verdict"] == "revise":
        reasons.append("CRITIC_REVISE")
    body = {"channel": channel, "brief_id": brief_id, "creative_id": creative_id, "targeting": t, "critic": c,
            "spend_ceiling_usd": brief["payload"].get("spend_ceiling_usd"), "launch": "not_requested"}
    if channel == "meta":
        body["lead_form"] = {"fields": ["first_name", "phone", "email"], "consent_checkbox": True,
                             "consent_text_needs_broker_approval": True}
    elif channel == "google":
        geo = t.get("geography", "")
        body["keywords"] = [f"sell my house {geo}", f"home value {geo}", f"homes for sale {geo}", f"realtor {geo}"]
        body["negatives"] = ["rent", "rental", "apartments", "jobs", "foreclosure listings free"]
    elif channel == "tiktok":
        body["format"] = {"type": "native short video", "needs": ["vertical footage", "spoken hook", "on-screen text"]}
    if not ch.get("active"):
        reasons.append("CHANNEL_NOT_ACTIVE_PLANNING_ONLY")
    return work.file(ctx, agent, "channel_campaign", body, "draft" if reasons else "needs_review", reasons,
                     subject=brief_id, owner=p.get("ads.budget_owner"), dedupe=f"{channel}:{brief_id}")
