"""04 Atlas: clean, source-linked contact records. Never merges, never contacts anyone."""
from __future__ import annotations

from ..util import iso, new_id, parse


def upsert_contact(ctx, data: dict) -> str:
    """Create or update a contact from a lead event or FUB person. Returns contact id."""
    db, now = ctx.db, ctx.now
    existing = None
    if data.get("fub_id"):
        existing = db.one("SELECT * FROM contacts WHERE organization_id=? AND fub_id=?", (db.tenant, str(data["fub_id"])))
    if not existing and data.get("phone"):
        existing = db.one("SELECT * FROM contacts WHERE organization_id=? AND phone=?", (db.tenant, _norm_phone(data["phone"])))
    fields = {k: data.get(k) for k in ("first_name", "last_name", "email", "source", "stage", "inquiry_type", "owner")
              if data.get(k) is not None}
    if data.get("phone"):
        fields["phone"] = _norm_phone(data["phone"])
    if data.get("consent_sms") is not None:
        fields["consent_sms"] = 1 if data["consent_sms"] else 0
    if data.get("last_human_activity_at"):
        fields["last_human_activity_at"] = data["last_human_activity_at"]
    if existing:
        fields["updated_at"] = iso(now)
        db.update_contact(existing["id"], **fields)
        ctx.say("atlas", "Updated contact record", existing["id"])
        return existing["id"]
    cid = new_id("c")
    created = data.get("created_at") or iso(now)
    db.x("INSERT INTO contacts(id,organization_id,fub_id,created_at,updated_at) VALUES(?,?,?,?,?)",
         (cid, db.tenant, str(data["fub_id"]) if data.get("fub_id") else None, created, iso(now)))
    db.update_contact(cid, **fields)
    ctx.say("atlas", f"New contact: {fields.get('first_name','?')} {fields.get('last_name','')} "
                     f"(source: {fields.get('source','unknown')})", cid)
    return cid


def _norm_phone(p: str) -> str:
    digits = "".join(ch for ch in str(p) if ch.isdigit())
    if len(digits) == 10:
        digits = "1" + digits
    return "+" + digits if digits else p


def coverage(ctx) -> dict:
    db = ctx.db
    total = db.one("SELECT COUNT(*) n FROM contacts WHERE organization_id=?", (db.tenant,))["n"]
    def missing(col):
        return db.one(f"SELECT COUNT(*) n FROM contacts WHERE organization_id=? AND ({col} IS NULL OR {col}='')", (db.tenant,))["n"]
    return {"contacts": total, "missing_phone": missing("phone"), "missing_email": missing("email"),
            "missing_owner": missing("owner"), "missing_source": missing("source")}


def duplicate_candidates(ctx) -> list[dict]:
    """Suggestions only. A human always decides merges."""
    db = ctx.db
    return db.q("SELECT lower(email) AS email, COUNT(*) AS n, GROUP_CONCAT(id) AS ids FROM contacts "
                "WHERE organization_id=? AND email IS NOT NULL GROUP BY lower(email) HAVING COUNT(*) > 1", (db.tenant,))


def poll_fub_replies(ctx, days: int = 14) -> int:
    """Read client replies from FUB's text history (read-only API) for contacts ROI is talking to.
    The first look at a contact only marks existing texts as seen, so old history never triggers a reply."""
    if not ctx.fub:
        return 0
    from datetime import timedelta
    since = iso(ctx.now - timedelta(days=days))
    active = ctx.db.q("SELECT DISTINCT c.id, c.fub_id FROM contacts c JOIN messages m ON m.contact_id=c.id "
                      "WHERE c.organization_id=? AND c.suppressed=0 AND c.fub_id IS NOT NULL AND m.direction='out' AND m.at>=?",
                      (ctx.db.tenant, since))
    new = 0
    for c in active:
        first_look = not ctx.db.one("SELECT 1 FROM seen WHERE organization_id=? AND provider='fub_text' AND contact_id=?",
                                    (ctx.db.tenant, c["id"]))
        try:
            texts = ctx.fub.text_messages(c["fub_id"], limit=25)
        except Exception as e:
            ctx.say("atlas", f"Could not read FUB texts: {e}", c["id"])
            continue
        for t in sorted(texts, key=lambda x: str(x.get("created", ""))):
            ref = str(t.get("id"))
            if ctx.db.one("SELECT 1 FROM seen WHERE organization_id=? AND provider='fub_text' AND ref=?",
                         (ctx.db.tenant, ref)):
                continue
            ctx.db.x("INSERT INTO seen(organization_id,provider,ref,contact_id,at) VALUES(?,'fub_text',?,?,?)",
                     (ctx.db.tenant, ref, c["id"], iso(ctx.now)))
            if first_look or not t.get("isIncoming"):
                continue
            body = t.get("message") or ""
            ctx.db.emit(ctx.now, "message.inbound", c["id"], {"body": body, "channel": "sms"}, 1)
            new += 1
        if first_look:
            ctx.db.x("INSERT INTO seen(organization_id,provider,ref,contact_id,at) VALUES(?,'fub_text',?,?,?) "
                     "ON CONFLICT(organization_id,provider,ref) DO NOTHING",
                     (ctx.db.tenant, f"first_look:{c['id']}", c["id"], iso(ctx.now)))
    if new:
        ctx.say("atlas", f"{new} new client repl{'y' if new == 1 else 'ies'} read from FUB")
    return new
