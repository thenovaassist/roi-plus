"""Quill: watermarked contract drafts from the broker-approved catalog, for a named licensed reviewer. Never sends."""
from __future__ import annotations

from .. import work


def draft(ctx, deal_id: str, form_key: str, terms: dict, sources: dict | None = None) -> dict:
    p = ctx.policy
    form = (p.get("quill.catalog") or {}).get(form_key)
    if not form:
        return work.file(ctx, "quill", "contract_draft", {"deal_id": deal_id, "form_key": form_key}, "blocked",
                         ["FORM_NOT_IN_APPROVED_CATALOG"], subject=deal_id)
    sources, fields, reasons = sources or {}, {}, []
    for f in form.get("required", []):
        v = (terms or {}).get(f)
        if v in (None, ""):
            fields[f] = {"value": None, "source": None, "status": "UNKNOWN"}
            reasons.append(f"MISSING_FIELD:{f}")
        elif not sources.get(f):
            fields[f] = {"value": v, "source": None, "status": "UNSOURCED"}
            reasons.append(f"NO_SOURCE:{f}")
        else:
            fields[f] = {"value": v, "source": sources[f], "status": "filled"}
    extra = sorted(set(terms or {}) - set(form.get("required", [])))
    if extra:
        reasons.append("UNUSUAL_PROVISIONS_FOR_REVIEWER")   # Quill never writes or interprets special provisions
    return work.file(ctx, "quill", "contract_draft", {
        "deal_id": deal_id, "form_key": form_key, "form_name": form.get("name"), "form_version": form.get("version"),
        "watermark": p.get("quill.watermark"), "fields": fields, "not_drafted": extra, "released": False},
        "needs_review", reasons, subject=deal_id)


def release(ctx, item_id: str, by: str) -> dict:
    """Only a named licensed reviewer releases a draft, and only when nothing is missing. Release is not delivery."""
    it = work.get(ctx, item_id)
    if not it or it["kind"] != "contract_draft":
        raise KeyError(item_id)
    if any(r.startswith(("MISSING_FIELD", "NO_SOURCE")) for r in it["reason_codes"]):
        raise PermissionError("Unresolved fields. Fill and source them, then draft again.")
    out = work.review(ctx, item_id, True, by, allowed=ctx.policy.get("quill.reviewers") or [])
    return work.set_status(ctx, item_id, out["status"], by, released=True, released_by=by)


def route_question(ctx, deal_id: str, question: str, form_version: str | None = None, language: str = "en") -> dict:
    """A client's question about a contract term goes to the reviewer word for word. No explanation is drafted."""
    return work.file(ctx, "quill", "contract_question", {"deal_id": deal_id, "question": question, "language": language,
                     "form_version": form_version, "answer": None}, "assigned", ["LICENSED_REVIEW_REQUIRED"], subject=deal_id)
