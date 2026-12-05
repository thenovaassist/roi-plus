# 04: How Messages Actually Send (Per CRM)

Goal: texts go out **from the agent's own CRM number, inside the CRM**, so leads see a familiar sender, the team sees the thread, and there's no extra Twilio number.

All sends go through the **crm-send-router** skill/tool. It picks the method per CRM and per team.

## Route priority (per team)
1. **Native API send**: the CRM sends the text through its official API.
2. **Native automation trigger**: ROI writes the message into a custom field, then applies a tag or starts a plan that makes the CRM send it.
3. **Twilio under the team's brand** (A2P 10DLC registered to the team), with every message logged to the CRM timeline.
4. **Browser automation as the agent**: last resort, low volume, written consent from the agent and the broker on file, and only after checking that CRM's terms. Not built by default.

## Follow Up Boss
- Checked 2026-12-04: `POST /v1/textMessages` **only logs** a text; FUB doesn't send it (recorded in `config/crm/fub.yaml`).
- Path A (route 2): message goes into a custom field (e.g. `roi_next_text`), then a tag (e.g. `roi_send_now`) triggers an automation/action plan that sends `%roi_next_text%`. TODO/VERIFY: confirm FUB automations can send a text automatically and can merge a custom field. Built as the `fub_automation` route, but it refuses to send until `courier.fub_automation.confirmed_by` names who tested it in the team's FUB. Custom fields are set as `customRoiNextText`; the tag is added with `mergeTags=true` and removed once the text shows on the timeline.
- Path B: apply to become a **registered FUB integration partner** (X-System key). It's needed for the textMessages log endpoint anyway, and it's the legitimate route to deeper access.
- Fallback: route 3, logging each message with `POST /v1/textMessages` so the timeline stays complete.
- Inbound: FUB webhooks for text events → Sofia.

## Lofty

Built as the `lofty_native` route (`roi/providers/lofty.py`). Checked against developer.lofty.com on 2026-12-04: body `{leadId, content}`, Bearer token, the caller needs manage permission on the lead and an active virtual number; a 200 means handed to the provider, not delivered.
- **Native send exists:** `POST https://api.lofty.com/v1.0/message/sms/send`. The text is recorded in the lead's communication history.
- Requires the team's Lofty text package and virtual number.
- Read replies via the communication/text history endpoints and webhooks.
- **Start the CRM integrations here.** It's the cleanest fully autonomous path.

## BoldTrail (kvCORE)
- Texts sent inside BoldTrail are logged on the contact automatically.
- VERIFY: no public "send text" API endpoint confirmed yet. Integrations appear to hook into **campaign actions**.
- Likely path: route 2, using a tag or campaign assignment that fires a BoldTrail text campaign with ROI's message. TODO: confirm with BoldTrail API docs or their partner team before building.
- Fallback: route 3 plus a log entry.

## Adding another CRM
Fill this template before building, then add `config/crm/<crm>.yaml` so Census can route agents on it:
```
CRM:
Native send API? (Y/N, endpoint, auth, rate limits)
Automation trigger path? (tag/campaign/plan + custom-field merge?)
Inbound reply webhook?
Log-only endpoint for external sends?
Terms of service on automation:
Partner program:
```

## Deliverability rules (all routes)
- Per-number daily send cap (EDIT: start at 50–75/agent/day and ramp up)
- Spread sends across the window. No bursts.
- Watch opt-out rate per number. If it passes EDIT 2%, Ledger alerts and the Orchestrator slows that number down.
