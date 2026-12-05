"""Compass: roleplay practice scored on the team's three checks. Private to the agent and the team lead."""
from __future__ import annotations

from .. import work


def start(ctx, agent_id: str, scenario: str) -> dict:
    sc = (ctx.policy.get("compass.scenarios") or {}).get(scenario)
    if not sc:
        return {"status": "blocked", "reason_codes": ["UNKNOWN_SCENARIO"]}
    # The hidden objection stays out of what the agent sees; the roleplay reveals it only when discovery earns it.
    item = work.file(ctx, "compass", "roleplay", {"agent": agent_id, "scenario": scenario, "hidden_objection": sc["hidden_objection"],
                     "score": None, "private": True}, "assigned", owner=agent_id)
    return {"status": "ready", "session_id": item["id"], "scenario": scenario, "brief": scenario.replace("_", " ")}


def score(ctx, session_id: str, checks: dict, observation: str, practice: str, evidence: dict | None = None) -> dict:
    it = work.get(ctx, session_id)
    if not it or it["kind"] != "roleplay":
        raise KeyError(session_id)
    names = ctx.policy.get("compass.checks", [])
    marks = {n: checks.get(n) for n in names}
    bad = [n for n, v in marks.items() if v not in ("met", "partly", "missed", "not_applicable")]
    if bad or not observation.strip() or not practice.strip():
        return {"status": "insufficient_data", "reason_codes": ["INCOMPLETE_SCORE"] + bad}
    total = sum(1 for v in marks.values() if v == "met")
    out = work.set_status(ctx, session_id, "done", "compass", checks=marks, score=total, out_of=len(names),
                          observation=observation.strip(), practice_action=practice.strip(), evidence=evidence or {})
    return {"status": "ready", "session_id": session_id, "score": total, "out_of": len(names), "checks": marks,
            "observation": out["payload"]["observation"], "practice_action": out["payload"]["practice_action"]}


def history(ctx, agent_id: str) -> list[dict]:
    return [{"scenario": r["payload"]["scenario"], "score": r["payload"].get("score"), "at": r["created_at"]}
            for r in work.find(ctx, agent="compass", kind="roleplay", status="done") if r["payload"].get("agent") == agent_id]
