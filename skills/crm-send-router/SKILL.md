---
name: crm-send-router
description: Send an approved lead message through the right channel for the team's CRM (native API, CRM automation trigger, or branded Twilio) and log it. Use only after compliance-gate returns PASS.
---

# CRM Send Router

See `docs/04-crm-sending.md` for per-CRM details.

## Steps
1. Require a `compliance-gate` PASS id. Without one, refuse.
2. Look up the team's route in `team_crm_config.send_route`:
   - `lofty_native` → `POST /v1.0/message/sms/send`
   - `fub_automation` → write the message to the custom field `roi_next_text`, then apply the tag `roi_send_now`; confirm via webhook or poll; remove the tag afterward
   - `boldtrail_campaign` → TODO: implement once the trigger path is confirmed
   - `twilio_branded` → send from the team's registered number, then log to the CRM timeline (FUB: `POST /v1/textMessages`)
3. Write an `agent_calls`/`messages` row **before** the result comes back (status `pending`), then update it to `sent` or `failed`. Logging never depends on send success.
4. On failure: retry once after 60s. On a second failure, mark `failed`, alert the Orchestrator, and do not switch routes automatically. A route change is a config decision.

## Output
```json
{"message_id":"...","route":"lofty_native","status":"sent|failed|pending","crm_activity_id":"...","error":null}
```

## Never
Send without a PASS · send from a number that isn't assigned to this team · use a browser-login route unless `send_route = browser_fallback` and the consent document id is present in config.
