"""The CRM send router (skills/crm-send-router): sends a client text that Guardian ALLOWED and the compliance gate
PASSED, by the team's route, and keeps the CRM timeline complete.

Routes (courier.send_route; a route change is a config decision, never automatic):
  lofty_native        Lofty's own send API from the agent's Lofty number; recorded in Lofty's history
  fub_automation      writes the text to a FUB custom field and applies a tag; the team's FUB automation sends it.
                      Only after the team confirmed in FUB that the automation sends texts and merges the field.
                      Confirmed by seeing the sent text on the FUB timeline, then the tag is removed
  twilio_branded      the team's A2P-registered Twilio number, then logged to the CRM timeline
  boldtrail_campaign  not built: the trigger path isn't confirmed yet
  browser_fallback    not built by default (needs written agent + broker consent and the CRM's terms checked)

Logging never depends on send success: the outbox row is written as pending before the call, then updated.
A failure retries once after courier.send_retry_seconds; a second failure is marked failed and the agent is told.
"""
from __future__ import annotations

from datetime import timedelta

from .util import dumps, iso, loads, parse

NOT_BUILT = {"boldtrail_campaign": "BOLDTRAIL_TRIGGER_NOT_CONFIRMED", "browser_fallback": "BROWSER_ROUTE_NOT_BUILT"}


def send(ctx, contact, payload, route: str) -> tuple[str, str, dict]:
    """Returns (status, provider_ref, detail). status: sent | crm_triggered | failed | blocked."""
    if route in NOT_BUILT:
        return "failed", "", {"why": NOT_BUILT[route], "route": route}
    if ctx.policy.mode != "live" and route != "twilio_branded":  # twilio_branded checks this itself
        from .providers.twilio import e164
        safe = {e164(n) for n in (ctx.policy.get("courier.safe_list") or [])}
        if e164(contact.get("phone")) not in safe:
            return "blocked", "", {"why": "NOT_ON_SAFE_LIST_BEFORE_LIVE", "route": route}
    if route == "twilio_branded":
        from .agents.courier import _twilio_client_text
        return _twilio_client_text(ctx, contact, payload)
    if route == "lofty_native":
        return _lofty(ctx, contact, payload)
    if route == "fub_automation":
        return _fub_automation(ctx, contact, payload)
    return "failed", "", {"why": "UNKNOWN_ROUTE", "route": route}


def _lofty(ctx, contact, payload):
    from .providers.lofty import LoftyError, LoftySMS
    if not contact.get("crm_id"):
        return "failed", "", {"why": "NO_CRM_ID"}
    try:
        client = getattr(ctx, "lofty", None) or LoftySMS(ctx.vault.get("LOFTY_ACCESS_TOKEN", "courier") if ctx.vault else None)
        r = client.send_sms(contact["crm_id"], payload["text"])
        return "sent", f"lofty:{r['messageId']}", {"provider": "lofty", "route": "lofty_native"}
    except (LoftyError, Exception) as e:
        return "failed", "", {"error": str(e)[:300], "route": "lofty_native"}


def _fub_automation(ctx, contact, payload):
    cfg = ctx.policy.get("courier.fub_automation") or {}
    if not cfg.get("confirmed_by"):
        return "failed", "", {"why": "FUB_AUTOMATION_NOT_CONFIRMED",
                              "fix": "Confirm in FUB that the automation sends the text and merges the field, then set "
                                     "courier.fub_automation.confirmed_by"}
    if not ctx.crm or not contact.get("crm_id"):
        return "failed", "", {"why": "NO_CRM"}
    try:
        ctx.crm.set_custom_field(contact["crm_id"], cfg.get("field", "customRoiNextText"), payload["text"])
        ctx.crm.add_tag(contact["crm_id"], cfg.get("tag", "roi_send_now"))
    except Exception as e:
        return "failed", "", {"error": str(e)[:300], "route": "fub_automation"}
    return "crm_triggered", f"fub-auto:{contact['crm_id']}", {"route": "fub_automation", "triggered_at": iso(ctx.now)}


def confirm_triggered(ctx) -> int:
    """fub_automation: mark a triggered text sent once it shows on the FUB timeline, then remove the tag.
    Past courier.fub_automation.confirm_minutes with no sign of it: mark it unconfirmed and tell the agent."""
    if not ctx.crm:
        return 0
    cfg = ctx.policy.get("courier.fub_automation") or {}
    wait = int(cfg.get("confirm_minutes", 15))
    done = 0
    for o in ctx.db.q("SELECT o.*, pr.payload AS ppayload FROM outbox o JOIN proposals pr ON pr.id=o.proposal_id "
                      "WHERE o.organization_id=? AND o.status='crm_triggered'", (ctx.db.tenant,)):
        c = ctx.db.contact(o["contact_id"])
        text = (loads(o["ppayload"]) or {}).get("text", "")
        seen = False
        try:
            seen = any(not t.get("incoming") and t.get("body", "").strip() == text.strip()
                       for t in ctx.crm.texts(c["crm_id"], 10))
        except Exception:
            pass
        if seen:
            try:
                ctx.crm.remove_tag(c["crm_id"], cfg.get("tag", "roi_send_now"))
            except Exception:
                pass
            _set(ctx, o["id"], "sent")
            ctx.db.add_message(ctx.now, c["id"], "out", "sms", "sofia", text)
            done += 1
        elif parse(o["at"]) < ctx.now - timedelta(minutes=wait):
            _set(ctx, o["id"], "unconfirmed")
            ctx.db.audit(ctx.now, "courier", "SEND_UNCONFIRMED", c["id"], None, outbox=o["id"], route="fub_automation")
            ctx.say("courier", "FUB automation didn't show the text on the timeline; check the automation", c["id"])
    return done


def _set(ctx, outbox_id, status, detail=None):
    if detail is None:
        ctx.db.x("UPDATE outbox SET status=? WHERE id=? AND organization_id=?", (status, outbox_id, ctx.db.tenant))
    else:
        ctx.db.x("UPDATE outbox SET status=?, detail=? WHERE id=? AND organization_id=?",
                 (status, dumps(detail), outbox_id, ctx.db.tenant))


def schedule_retry(ctx, outbox_id: str, proposal_id: str, contact_id: str):
    eid = ctx.db.emit(ctx.now, "send.retry", contact_id, {"outbox_id": outbox_id, "proposal_id": proposal_id}, 1)
    after = ctx.now + timedelta(seconds=int(ctx.policy.get("courier.send_retry_seconds", 60)))
    ctx.db.x("UPDATE events SET run_after=? WHERE id=?", (iso(after), eid))


def retry(ctx, outbox_id: str, proposal_id: str):
    """Second and last try. Re-checks Guardian's hard rules first: an opt-out or takeover since then wins."""
    from .agents import guardian
    from .agents.compliance import send_route
    o = ctx.db.one("SELECT * FROM outbox WHERE id=? AND organization_id=?", (outbox_id, ctx.db.tenant))
    pr = ctx.db.one("SELECT * FROM proposals WHERE id=? AND organization_id=?", (proposal_id, ctx.db.tenant))
    if not o or not pr or o["status"] != "retrying":
        return
    payload, c = loads(pr["payload"]) or {}, ctx.db.contact(o["contact_id"])
    still = guardian._hard_denies(ctx, pr["agent"], pr["capability"], c, payload)
    if still:
        _set(ctx, outbox_id, "blocked", {"why": still})
        return
    status, ref, detail = send(ctx, dict(c), payload, send_route(ctx))
    if status == "failed":
        _set(ctx, outbox_id, "failed", {**detail, "attempt": 2})
        ctx.db.audit(ctx.now, "courier", "SEND_FAILED", c["id"], None, outbox=outbox_id, route=send_route(ctx))
        ctx.say("courier", f"Text failed twice ({detail.get('why') or detail.get('error')}); the agent should follow up", c["id"])
        return
    ctx.db.x("UPDATE outbox SET status=?, provider_ref=?, attempt=2 WHERE id=? AND organization_id=?",
             (status, ref, outbox_id, ctx.db.tenant))
    if status == "sent":
        ctx.db.add_message(ctx.now, c["id"], "out", payload.get("channel", "sms"), pr["agent"], payload["text"])
        ctx.db.update_contact(c["id"], last_touch_at=iso(ctx.now))
