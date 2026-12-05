"""Census, part three: every contact labeled and ranked into the team's ROI Outreach List
(skills/crm-census-analysis).

Per contact (rules first; Haiku only when the rules aren't sure, Sonnet when Haiku isn't either):
  segment     seller | buyer | past_client | sphere | renter | investor | agent_referral | unknown
  intent      high | medium | low | none          timeline  <90d | 90-180d | 180d+ | unknown
  consent     text_ok | email_only | unknown | opted_out      contactable  true only with text_ok, a textable
              number, no opt-out, and no deal underway
Never infers a protected-class trait. Segments come from behavior and stated intent only (tags, stage, lists).

Score (in code, not the model): intent x timeline x recency x segment value x contactable, weights in census.weights.
Output: census_labels (one row per contact per run), outreach_list (ranked with a reason), and a segment report.
Weekly full run, daily incremental (contacts with activity since the last run).
"""
from __future__ import annotations

import re
from collections import Counter
from datetime import timedelta

from ..util import dumps, iso, loads, new_id, parse

SEGMENTS = ["seller", "buyer", "past_client", "sphere", "renter", "investor", "agent_referral", "unknown"]
# census.classify_name kinds -> label segments
KIND_TO_SEGMENT = {"seller": "seller", "buyer": "buyer", "past_client": "past_client", "renter": "renter",
                   "investor": "investor", "nurture": "unknown", "unknown": "unknown", "new_leads": "unknown",
                   "agent_list": "unknown"}
INTENT = [("high", r"\b(hot|ready|asked value|cma request|wants? (a )?showing|appointment|pre-?approved|listing appt)\b"),
          ("medium", r"\b(warm|engaged|active|replied|nurture.?a)\b"),
          ("low", r"\b(cold|long.?term|someday|maybe|nurture)\b")]
TIMELINE = [("<90d", r"\b(0.?(-|to).?3 ?months?|asap|now|this month|30 days|60 days|90 days)\b"),
            ("90-180d", r"\b(3.?(-|to).?6 ?months?|this year|spring|summer)\b"),
            ("180d+", r"\b(6.?(-|to).?12 ?months?|12\+? ?months?|next year|1 year|long.?term)\b")]
OPT_OUT = re.compile(r"\b(dnc|do not (call|contact|text)|opted? ?out|unsubscrib|stop)\b", re.I)
SPHERE = re.compile(r"\b(sphere|soi|friends?|family|referral partner)\b", re.I)
AGENT_REF = re.compile(r"\b(agent referral|referral agent|relocation partner)\b", re.I)
CLOSED_STAGES = {"under contract", "pending", "active client", "closed", "trash"}


def _match(rules, text):
    for label, pat in rules:
        if re.search(pat, text, re.I):
            return label
    return None


def label(ctx, person: dict, kinds: list[str], consented_tags: set) -> dict:
    """Rules-based label for one CRM person. kinds = Census kinds of the lists/ponds they're in."""
    from .census import classify_name
    words = " | ".join([*(person.get("tags") or []), person.get("stage") or "", person.get("source") or ""])
    votes = Counter(KIND_TO_SEGMENT.get(k, "unknown") for k in kinds if k)
    for t in [*(person.get("tags") or []), person.get("stage") or ""]:
        k = classify_name(str(t), [])
        if k:
            votes[KIND_TO_SEGMENT.get(k, "unknown")] += 2      # the person's own tags outweigh list membership
    if SPHERE.search(words):
        votes["sphere"] += 2
    if AGENT_REF.search(words):
        votes["agent_referral"] += 2
    votes.pop("unknown", None)
    ranked = votes.most_common()
    segment = ranked[0][0] if ranked else "unknown"
    ambiguous = len(ranked) > 1 and ranked[1][1] >= ranked[0][1]
    intent = _match(INTENT, words) or ("medium" if segment in ("seller", "buyer") else "low" if segment != "unknown" else "none")
    timeline = _match(TIMELINE, words) or "unknown"
    tags_low = {t.lower() for t in (person.get("tags") or [])}
    stage = (person.get("stage") or "").lower()
    from ..crm.base import textable_phone
    phone = textable_phone(person)
    from .compliance import suppressed_globally
    if OPT_OUT.search(words) or (phone and suppressed_globally(ctx, phone)) or any(
            p.get("dnc") for p in (person.get("phones") or [])):
        consent = "opted_out"
    elif tags_low & consented_tags or (person.get("source") or "") in (ctx.policy.get("consent.consented_sources") or []):
        consent = "text_ok"
    else:
        consent = "email_only" if person.get("email") and not phone else "unknown"
    signals = []
    last = parse(person.get("last_activity"))
    if last and last > ctx.now - timedelta(days=7):
        signals.append("active_7d")
    if re.search(r"\b(value|cma|valuation)\b", words, re.I):
        signals.append("asked_value")
    contactable = consent == "text_ok" and bool(phone) and stage not in CLOSED_STAGES
    conf = 0.9 if segment != "unknown" and not ambiguous else 0.6 if segment != "unknown" else 0.4
    return {"crm_id": str(person.get("crm_id")), "segment": segment, "intent": intent, "timeline": timeline,
            "signals": signals, "consent": consent, "contactable": contactable, "confidence": conf,
            "ambiguous": ambiguous, "owner": person.get("assigned_user_id"), "notes": "", "labeled_by": "rules",
            "last_activity": person.get("last_activity")}


MODEL_SYSTEM = """Label one real estate CRM contact for outreach. Use behavior and stated intent only (stage, tags,
source, list names, activity). Never infer race, religion, national origin, sex, familial status, disability or any
other protected trait. Return JSON: {"segment":"seller|buyer|past_client|sphere|renter|investor|agent_referral|unknown",
"intent":"high|medium|low|none","timeline":"<90d|90-180d|180d+|unknown","confidence":0.0,"notes":"one line"}"""


def model_label(ctx, person: dict, rough: dict) -> dict:
    """Haiku when the rules aren't sure; one Sonnet retry when Haiku isn't either. Consent never comes from a model."""
    from ..routing import call_model
    data = dumps({k: person.get(k) for k in ("stage", "tags", "source", "last_activity")} | {"rules_guess": rough["segment"]})
    triggers = ["AMBIGUOUS"] if rough.get("ambiguous") else []
    out = call_model(ctx, "census", MODEL_SYSTEM, data, task_type="classify", want_json=True, max_tokens=150,
                     triggers=triggers, lead_id=rough["crm_id"])
    if isinstance(out, dict) and float(out.get("confidence") or 0) < float(ctx.policy.get("routing.escalation.thresholds.t3_min_confidence", 0.8)):
        again = call_model(ctx, "census", MODEL_SYSTEM, data, task_type="classify", want_json=True, max_tokens=150,
                           triggers=["LOW_CONFIDENCE"], lead_id=rough["crm_id"])
        out = again if isinstance(again, dict) else out
    if not isinstance(out, dict) or out.get("segment") not in SEGMENTS:
        return rough
    return {**rough, "segment": out["segment"], "intent": out.get("intent") or rough["intent"],
            "timeline": out.get("timeline") or rough["timeline"], "confidence": float(out.get("confidence") or 0.5),
            "notes": str(out.get("notes") or "")[:200], "labeled_by": "model"}


def score(ctx, lab: dict) -> float:
    w = ctx.policy.get("census.weights") or {}
    if not lab["contactable"]:
        return 0.0
    last = parse(lab.get("last_activity"))
    days = (ctx.now - last).days if last else 9999
    rec = w.get("recency") or {}
    recency = rec.get("hot", 1.0) if days <= 30 else rec.get("warm", 0.8) if days <= 180 else \
        rec.get("cool", 0.6) if days <= 540 else rec.get("cold", 0.4)
    return round((w.get("intent") or {}).get(lab["intent"], 0.2) * (w.get("timeline") or {}).get(lab["timeline"], 0.5)
                 * recency * (w.get("segment") or {}).get(lab["segment"], 0.5), 4)


def _people(ctx, since=None):
    """Everyone in the CRM map's lists and ponds, with the Census kinds of the segments they're in."""
    from .census import latest
    m = latest(ctx)
    if not m:
        return {}
    cap = int(ctx.policy.get("census.label_max_contacts", 20000))
    page = int(ctx.policy.get("outreach.page_size", 100))
    seen: dict[str, tuple[dict, list]] = {}
    for seg in m["data"].get("segments", []):
        if seg["type"] not in ("list", "pond") or seg.get("kind") == "excluded":
            continue
        off = 0
        while len(seen) < cap:
            try:
                batch = ctx.crm.segment_people(seg["type"], seg["id"], limit=page, offset=off)
            except Exception:
                break
            if not batch:
                break
            for p in batch:
                if since and (parse(p.get("last_activity")) or since) < since:
                    continue
                cid = str(p.get("crm_id"))
                if cid in seen:
                    seen[cid][1].append(seg["kind"])
                else:
                    seen[cid] = (p, [seg["kind"]])
            off += page
            if len(batch) < page:
                break
    return seen


def run(ctx, full: bool = True) -> dict:
    p = ctx.policy
    prev = latest_run(ctx)
    since = parse(prev["created_at"]) if (prev and not full) else None
    people = _people(ctx, since)
    consented = {t.lower() for t in (p.get("consent.consent_tags") or [])}
    rid = new_id("cen")
    labels = []
    model_cap = int(p.get("census.model_labels_per_run", 500))
    used = 0
    for cid, (person, kinds) in people.items():
        lab = label(ctx, person, kinds, consented)
        if lab["confidence"] < float(p.get("routing.escalation.thresholds.t3_min_confidence", 0.8)) and used < model_cap \
                and ctx.llm and getattr(ctx.llm, "available", False):
            lab = model_label(ctx, person, lab)
            used += 1
        lab["score"] = score(ctx, lab)
        labels.append(lab)
    if not full and prev:  # incremental: carry forward everyone unchanged since the last run
        changed = {l["crm_id"] for l in labels}
        for r in ctx.db.q("SELECT * FROM census_labels WHERE organization_id=? AND run_id=?", (ctx.db.tenant, prev["run_id"])):
            if r["crm_id"] not in changed:
                lab = {**dict(r), "signals": loads(r["signals"]) or [], "contactable": bool(r["contactable"]),
                       "confidence": float(r["confidence"] or 0)}
                lab["score"] = score(ctx, lab)
                labels.append(lab)
    for l in labels:
        ctx.db.x("INSERT INTO census_labels(organization_id,run_id,crm_id,segment,intent,timeline,signals,consent,contactable,"
                 "confidence,owner,notes,labeled_by,labeled_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 (ctx.db.tenant, rid, l["crm_id"], l["segment"], l["intent"], l["timeline"], dumps(l["signals"]),
                  l["consent"], bool(l["contactable"]), l["confidence"], l.get("owner"), l.get("notes"), l["labeled_by"],
                  iso(ctx.now)))
    ranked = sorted([l for l in labels if l["score"] > 0], key=lambda l: -l["score"])
    for i, l in enumerate(ranked, 1):
        ctx.db.x("INSERT INTO outreach_list(organization_id,run_id,rank,crm_id,score,segment,reason,suggested_agent,created_at) "
                 "VALUES(?,?,?,?,?,?,?,?,?)", (ctx.db.tenant, rid, i, l["crm_id"], l["score"], l["segment"], _reason(l),
                                               "outreach" if not l.get("owner") else "outreach:check_in", iso(ctx.now)))
    report = synthesize(ctx, labels, ranked, prev)
    ctx.db.audit(ctx.now, "census", "CENSUS_LABELS", run_id=rid, full=full, contacts=len(labels), ranked=len(ranked),
                 model_labels=used, report=report)
    ctx.say("census", report["summary"])
    return {"run_id": rid, "labels": len(labels), "ranked": len(ranked), "report": report}


def _reason(l) -> str:
    bits = [l["segment"].replace("_", " "), f"{l['intent']} intent"]
    if l["timeline"] != "unknown":
        bits.append(f"timeline {l['timeline']}")
    bits += [s.replace("_", " ") for s in l["signals"]]
    return ", ".join(bits)


def latest_run(ctx) -> dict | None:
    r = ctx.db.one("SELECT detail, at FROM audit WHERE organization_id=? AND action='CENSUS_LABELS' ORDER BY id DESC LIMIT 1",
                   (ctx.db.tenant,))
    if not r:
        return None
    d = loads(r["detail"]) or {}
    return {"run_id": d.get("run_id"), "created_at": r["at"], "report": d.get("report")}


def synthesize(ctx, labels, ranked, prev) -> dict:
    """The segment report. The numbers are code; with a model available, Fable writes the 7-day focus paragraph."""
    sizes = Counter(l["segment"] for l in labels)
    before = ((prev or {}).get("report") or {}).get("segment_sizes") or {}
    phones = Counter()
    hygiene = {"unknown_consent": sum(1 for l in labels if l["consent"] == "unknown"),
               "opted_out": sum(1 for l in labels if l["consent"] == "opted_out"),
               "no_owner": sum(1 for l in labels if not l.get("owner"))}
    top = [{"crm_id": l["crm_id"], "score": l["score"], "reason": _reason(l)} for l in ranked[:10]]
    stale = sum(1 for l in ranked if not parse(l.get("last_activity")) or
                parse(l.get("last_activity")) < ctx.now - timedelta(days=30))
    by_seg = Counter()
    for l in ranked:
        by_seg[l["segment"]] += l["score"]
    focus = by_seg.most_common(1)[0][0] if by_seg else None
    rep = {"segment_sizes": dict(sizes), "change": {k: sizes.get(k, 0) - before.get(k, 0) for k in set(sizes) | set(before)},
           "top10": top, "under_worked": stale, "hygiene": hygiene, "focus": focus, "contacts": len(labels),
           "contactable": len(ranked)}
    rep["summary"] = (f"Census labeled {len(labels)} contacts; {len(ranked)} are reachable for automated texts "
                      f"(unknown consent {hygiene['unknown_consent']}, opted out {hygiene['opted_out']}). "
                      f"Focus this week: {focus.replace('_', ' ') if focus else 'none yet'}.")
    if ranked and ctx.llm and getattr(ctx.llm, "available", False):
        from ..routing import call_model
        txt = call_model(ctx, "census_synthesis", "You write a short weekly CRM focus note for a real estate team lead. "
                         "Plain words, no hype, no em dashes, 5 sentences max. Behavior and stated intent only.",
                         dumps({k: v for k, v in rep.items() if k != "summary"}), task_type="census_synthesis",
                         tier="T1", max_tokens=400)
        if txt:
            rep["focus_note"] = txt.strip()
    return rep


def outreach_list(ctx, limit: int = 100) -> list[dict]:
    r = latest_run(ctx)
    if not r:
        return []
    return ctx.db.q("SELECT * FROM outreach_list WHERE organization_id=? AND run_id=? ORDER BY rank LIMIT ?",
                    (ctx.db.tenant, r["run_id"], limit))


def due(ctx) -> tuple[bool, bool]:
    """(run now?, full?) Full weekly; incremental daily at census.labels_at."""
    from zoneinfo import ZoneInfo
    r = latest_run(ctx)
    if not r:
        return True, True
    last = parse(r["created_at"])
    if last < ctx.now - timedelta(days=int(ctx.policy.get("census.refresh_days", 7))):
        return True, True
    tz = ZoneInfo(ctx.policy.tz)
    hh, mm = map(int, str(ctx.policy.get("census.labels_at", "06:30")).split(":"))
    today_at = ctx.now.astimezone(tz).replace(hour=hh, minute=mm, second=0, microsecond=0)
    return (ctx.now >= today_at and last < today_at), False
