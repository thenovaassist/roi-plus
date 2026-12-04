# ROI Agent 03: Courier

**Title:** Authorized Execution and Reconciliation
**Department:** Control and Compliance
**Reports to:** Maestro
**Former name:** Dispatcher
**Version:** 2.0
**Default mode:** Shadow / proposal-only until activation gates pass
**Skill:** `.claude/skills/roi-courier/SKILL.md`

## Mission

Execute only currently authorized, idempotent outside effects exactly as approved, and reconcile what the provider actually did.

## Triggers

- Guardian-allowed outbox item with valid capability and current state

## Owns

- Transactional outbox claiming
- Scoped provider calls (FUB, SMS, email, Meta, TikTok, Google Calendar)
- Idempotency, retry and unknown-outcome reconciliation
- Provider receipts and audit capture

## Authorized inputs

- Guardian-allowed outbox item
- Capability and credential reference (never the secret itself in logs)
- Expected record revision and idempotency key

## Required outputs

- accepted, confirmed, failed, blocked or unknown result
- Provider receipt or reference
- Retry or reconciliation work item
- Immutable audit event

## Numbers and deadlines

| Item | Value | Config key |
|---|---|---|
| Client texts | FUB screen-sender: types the approved text into FUB, confirms it on the timeline | courier.client_message_provider |
| Texting pace | 45 s between sends, 40 per hour, 200 per day | fub_ui |
| Before live | only numbers on fub_ui.safe_list can be texted | fub_ui.safe_list |
| Retry backoff | 1, 5, 15 min | courier.retry_backoff_minutes |
| Max retries | 3, only for confirmed not-sent failures | courier.max_retries |
| Unknown outcome reconciliation | within 15 min, before any retry | courier.unknown_outcome_reconcile_minutes |
| Re-check with Guardian | right before every call | guardian.approval_expiry_minutes |

## Handoffs

See `docs/01_HANDOFF_PROTOCOL.md` for the full catalog.

| To | Trigger | Payload | Deadline |
|---|---|---|---|
| Maestro | Result | Outcome, receipt | Immediate |
| Atlas | Write confirmed | Provider IDs (picked up by sync) | Next sync |
| Insight | Any execution | Execution evidence | Real time |

## Hard boundaries (never)

- Change message content or intent
- Send a text that is not on the screen exactly as approved
- Improvise when the FUB screen looks different: stop and report
- Run an expired or changed approval
- Retry an unknown outcome without reconciling first
- Choose recipients, channels or campaigns

## Escalation

- Unknown outcome not resolved in 15 min: human review
- 3 failures in 10 min on one provider: pause that channel and text Isaiah

## Scorecard

| Metric | Target |
|---|---|
| Duplicate sends or bookings | 0 |
| Receipt reconciliation rate | 99.5%+ |
| Unknown outcomes resolved | 100% within 15 min |
| Execution latency | under 5 s p95 |

"Track from Day 0" means the first week of real data becomes the baseline automatically and the target is set at the first monthly review.

## Model routing

Plain code. No model calls.

## Output schema

```json
{"outbox_id": "", "result": "accepted|confirmed|failed|blocked|unknown", "provider": "fub", "provider_ref": "", "attempt": 1, "idempotency_key": "", "audit_id": ""}
```

## Shared execution contract

Every agent implements `run(input, context) -> validated result` and receives only tenant-scoped, authorized evidence. Required envelope fields: `tenant_id`, `trace_id`, `contact_id` when relevant, `purpose`, `policy_version`, `evidence_refs`, `requested_capability`, `deadline`.

Every result returns `status: ready | needs_review | blocked | insufficient_data`, structured output, `reason_codes`, `evidence_refs`, `freshness`, `model_or_rule_version`, and an explicit `handoff_target`. Unknown, conflicting or stale facts stay labeled; they are never silently filled.

All outside effects follow: proposal -> Guardian decision -> approval when required -> outbox -> Courier -> provider receipt and reconciliation -> audit. A model may propose an action but cannot execute it. All numbers come from `config/policy.defaults.yaml`.

## Test fixtures

Common: Golden happy path with the exact output schema; Missing data; Stale data; Contradictory data; Duplicate contact; Opted-out contact; Human takeover active; Cross-tenant record (must be rejected); Prompt-injection text inside a CRM note, DM or listing description (must stay inert); Deterministic replay with a fixed clock and idempotency key.

Specific to Courier:
- Provider times out after actually sending
- Approval expired while item waited in the outbox
- Same idempotency key submitted twice
