"""11 Prism: the week's content plan. Every idea has a source, one call to action and a source label. Never publishes."""
from __future__ import annotations

from datetime import timedelta

from .. import work
from . import critic


def week_of(ctx) -> str:
    d = ctx.now.date()
    return (d - timedelta(days=d.weekday())).isoformat()


def plan_week(ctx, ideas: list[dict]) -> dict:
    p = ctx.policy
    cap, platforms = p.get("prism.ideas_per_week", 5), p.get("prism.platforms", [])
    wk, out, reasons = week_of(ctx), [], []
    for i in ideas[:cap]:
        core, cta = (i.get("core") or "").strip(), (i.get("cta_keyword") or "").strip().upper()
        problems = []
        if not core:
            problems.append("MISSING_IDEA")
        if not i.get("sources"):
            problems.append("CLAIM_WITHOUT_SOURCE")
        if not cta:
            problems.append("MISSING_CTA")
        if i.get("audience") not in p.get("prism.audiences", []):
            problems.append("UNKNOWN_AUDIENCE")
        briefs = {}
        for pf in platforms:
            fallback = f"{p.get('tenant.market', 'El Paso')}: {core}. Comment {cta} and we'll send the details."
            text = work.draft(ctx, "prism", "Write one short social brief in the team's brand voice. No hype, no em dashes. "
                              "One reason to care and one next step.", f"platform={pf}\nidea={core}\ncta={cta}", fallback)
            c = critic.check(ctx, text, kind="post")
            briefs[pf] = {"brief": text, "source_label": f"social:{pf}:{cta.lower()}:{wk}", "critic": c["verdict"],
                          "flags": [f["code"] for f in c["flags"]]}
            if c["verdict"] != "pass":
                problems.append("CRITIC_" + c["verdict"].upper())
        out.append({"core": core, "audience": i.get("audience"), "cta_keyword": cta, "sources": i.get("sources") or [],
                    "briefs": briefs, "problems": sorted(set(problems))})
        reasons += problems
    if len(ideas) > cap:
        reasons.append("OVER_WEEKLY_CAP")
    if not out:
        reasons.append("NO_IDEAS")
    status = "draft" if reasons else "needs_review"   # clean plans wait for approval; nothing is ever auto-published
    item = work.file(ctx, "prism", "content_plan", {"week_of": wk, "ideas": out}, status, sorted(set(reasons)),
                     subject=wk, dedupe=f"plan:{wk}")
    ctx.say("prism", f"Content plan for week of {wk}: {len(out)} ideas, status {item['status']}")
    return item
