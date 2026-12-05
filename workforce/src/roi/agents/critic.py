"""Critic: fair-housing and broker review of every post and ad (words and targeting). Pass, revise or hold."""
from __future__ import annotations

from .. import work
from .guardian import ADVICE, BANNED


def check(ctx, text: str, targeting: dict | None = None, kind: str = "post") -> dict:
    """Pure check, no side effects. kind: post | ad."""
    p, low, flags = ctx.policy, (text or "").lower(), []
    for ph in p.get("critic.steering_phrases", []):
        if ph in low:
            flags.append({"code": "STEERING_OR_PREFERENCE", "phrase": ph, "level": "revise",
                          "fix": "Describe a verified property feature instead (bedrooms, yard, distance in miles)."})
    for ph in p.get("critic.unverifiable_claims", []):
        if ph in low:
            flags.append({"code": "UNVERIFIABLE_CLAIM", "phrase": ph, "level": "revise", "fix": "Remove it or cite the source."})
    for ph in BANNED:
        if ph in low:
            flags.append({"code": "BANNED_PHRASE", "phrase": ph, "level": "revise", "fix": "Say it plainly."})
    if "—" in (text or ""):
        flags.append({"code": "EM_DASH", "phrase": "—", "level": "revise", "fix": "Use a comma or a period."})
    if ADVICE.search(text or ""):
        flags.append({"code": "LICENSED_ADVICE", "phrase": ADVICE.search(text).group(0), "level": "hold",
                      "fix": "Financing, contract and legal statements go to a licensed person."})
    if kind == "ad":
        t = targeting or {}
        for k in p.get("critic.blocked_targeting", []):
            if t.get(k) not in (None, "", [], {}):
                flags.append({"code": "RESTRICTED_TARGETING", "phrase": k, "level": "hold",
                              "fix": "Housing ads cannot target or exclude by this. Remove it."})
        want = p.get("critic.special_ad_category", "HOUSING")
        if t.get("special_ad_category") != want:
            flags.append({"code": "MISSING_HOUSING_CATEGORY", "phrase": str(t.get("special_ad_category")), "level": "hold",
                          "fix": f"Set the special ad category to {want}."})
        if p.get("critic.require_team_name_in_ads") and p.get("tenant.team_name", "") not in (text or ""):
            flags.append({"code": "MISSING_BROKERAGE_IDENTIFIER", "phrase": "", "level": "revise",
                          "fix": "Name the team (and the broker once set)."})
    levels = {f["level"] for f in flags}
    verdict = "hold" if "hold" in levels else "revise" if "revise" in levels else "pass"
    return {"verdict": verdict, "flags": flags}


def review(ctx, text: str, targeting: dict | None = None, kind: str = "post", subject: str | None = None) -> dict:
    """Check and file the result. A pass still needs a person's approval before anything is published."""
    out = check(ctx, text, targeting, kind)
    status = {"pass": "needs_review", "revise": "draft", "hold": "held"}[out["verdict"]]
    item = work.file(ctx, "critic", f"{kind}_review", {"text": text, "targeting": targeting or {}, **out}, status,
                     [f["code"] for f in out["flags"]], subject=subject)
    return {**out, "item_id": item["id"], "status": item["status"]}
