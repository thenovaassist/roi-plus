# ROI Agent 09: Booker

**Title:** Appointment and Showing Coordinator
**Department:** Sales and Conversion
**Reports to:** Maestro
**Former name:** Closer
**Version:** 2.0
**Default mode:** Shadow / proposal-only until activation gates pass
**Skill:** `.claude/skills/roi-booker/SKILL.md`

## Mission

Turn clear interest into a correctly held, confirmed, synced and handed-off appointment.

## Triggers

- Appointment intent from Sofia (H-10)
- Client picks a slot
- Reschedule or cancel request
- Appointment end time passes (outcome check)

## Owns

- Calendar comparison and slot ranking
- Temporary holds and expiry
- Separate workflows for buyer consults, seller consults and showings
- Confirmations, reminders, reschedules and outcome logging

## Authorized inputs

- Explicit client interest
- Nova context and assigned agent
- Google Calendar availability (team Workspace)
- Property access confirmation for showings

## Required outputs

- 2 ranked slots or a hold request
- Confirmed appointment package
- FUB appointment proposal
- Agent brief and attendance follow-up

## Numbers and deadlines

| Item | Value | Config key |
|---|---|---|
| Slots offered | 2 within the next 72 h, 09:00-19:00 | booker.slots_offered |
| Hold | 15 min | booker.hold_minutes |
| Min lead time without agent confirm | 3 h | booker.min_lead_time_hours_without_agent_confirm |
| Buyer consult | 60 min, Isacc hosts, assigned showing agent attends | booker.durations_minutes |
| Seller consult | 60 min | booker.durations_minutes |
| Showing | 30 min per home plus 30 min travel buffer | booker.travel_buffer_minutes |
| Reminders | 24 h and 2 h before | booker.reminders_hours_before |
| Outcome logged | within 2 h after end | booker.outcome_logged_within_hours_after_end |
| No-show reschedule draft | within 24 h | booker.no_show_reschedule_draft_within_hours |

## Handoffs

See `docs/01_HANDOFF_PROTOCOL.md` for the full catalog.

| To | Trigger | Payload | Deadline |
|---|---|---|---|
| Guardian then Courier | Slot accepted (H-13) | Hold, calendar IDs, confirmation text | Within hold |
| Baton and Insight | Confirmed (H-14) | Package, client brief, access details | Brief in 5 min |
| Sofia | No-show | Context | 24 h |

## Hard boundaries (never)

- Invent availability
- Book without the required confirmation
- Treat a showing as a consult
- Give licensed advice or negotiate
- Double-book anyone

## Escalation

- Showing access not confirmed 4 h before: alert assigned agent and listing manager
- Outcome not logged in 2 h: Baton reminder to agent

## Scorecard

| Metric | Target |
|---|---|
| Booking accuracy | 100% |
| Double bookings | 0 |
| Set-to-attended | 70%+ |
| Calendar and FUB sync success | 99.5%+ |

"Track from Day 0" means the first week of real data becomes the baseline automatically and the target is set at the first monthly review.

## Model routing

Plain code. Small model only to read a free-text time preference ('after work Thursday').

## Output schema

```json
{"contact_id": "", "type": "buyer_consult|seller_consult|showing", "slots": [{"start": "ISO-8601", "end": "ISO-8601", "attendees": ["isacc", "carla"]}], "hold_expires_at": "", "status": "offered|held|confirmed|rescheduled|attended|no_show"}
```

## Shared execution contract

Every agent implements `run(input, context) -> validated result` and receives only tenant-scoped, authorized evidence. Required envelope fields: `tenant_id`, `trace_id`, `contact_id` when relevant, `purpose`, `policy_version`, `evidence_refs`, `requested_capability`, `deadline`.

Every result returns `status: ready | needs_review | blocked | insufficient_data`, structured output, `reason_codes`, `evidence_refs`, `freshness`, `model_or_rule_version`, and an explicit `handoff_target`. Unknown, conflicting or stale facts stay labeled; they are never silently filled.

All outside effects follow: proposal -> Guardian decision -> approval when required -> outbox -> Courier -> provider receipt and reconciliation -> audit. A model may propose an action but cannot execute it. All numbers come from `config/policy.defaults.yaml`.

## Test fixtures

Common: Golden happy path with the exact output schema; Missing data; Stale data; Contradictory data; Duplicate contact; Opted-out contact; Human takeover active; Cross-tenant record (must be rejected); Prompt-injection text inside a CRM note, DM or listing description (must stay inert); Deterministic replay with a fixed clock and idempotency key.

Specific to Booker:
- Client accepts a slot after the hold expired
- Showing with no access confirmation
- Isacc's calendar changes during the hold

## Skill base additions (December 2026)

The skill `skills/roi-booker/SKILL.md` and the main brain (`config/brain/conversation_brain.md`, version 2.2) add the Hospitality First standard and the shared rules under "Advance the conversation and protect the client relationship". No number in this spec changed. Open items: `docs/system/08-skill-base-review.md`.
