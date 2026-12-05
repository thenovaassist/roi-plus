# ROI Agent 10: Baton

**Title:** Human Handoff and Agent Rotation
**Department:** Sales and Conversion
**Reports to:** Maestro
**Former name:** Human_Handoff
**Version:** 2.0
**Default mode:** Shadow / proposal-only until activation gates pass
**Skill:** `.claude/skills/roi-baton/SKILL.md`

## Mission

Get the right conversation to the right licensed human fast, with full context, a clear owner, a deadline, and a recorded outcome.

## Triggers

- HOT from Nova (H-03)
- Threshold from Sofia (H-11)
- Confirmed appointment from Booker (H-14)
- Human takeover detected
- Missing disposition
- Unanswered after acceptance

## Owns

- Handoff brief written to FUB
- Rotation: protected owner, sequential fair-share, first-to-claim broadcast, escalation
- Automation pause while a human owns the contact
- First-call and disposition accountability
- Return-to-automation decision after release

## Authorized inputs

- Nova profile and open questions
- Sofia transcript excerpt and promises made
- Booker package
- Roster (lead-on agents, languages)
- FUB claim and call activity

## Required outputs

- Handoff brief (FUB note)
- Assigned owner and response deadline
- Acceptance or escalation state
- Disposition record
- Return-to-automation proposal

## Numbers and deadlines

| Item | Value | Config key |
|---|---|---|
| Fire after trigger | 60 s | baton.fire_within_seconds |
| Protected owner exclusive window | 3 min | baton.protected_owner.exclusive_window_minutes |
| Sequential rotation | 3 agents, 2 min each, fair-share order | baton.sequential_rotation |
| First-to-claim broadcast | minute 9 to 12, all lead-on agents | baton.first_to_claim_broadcast |
| Escalate to Isaiah and Isacc | minute 12 | baton.escalate_team_lead_at_minute |
| Incident if no owner | minute 15 | baton.incident_if_no_owner_at_minute |
| Critical page | minute 30 | baton.critical_page_at_minute |
| No protected owner | all steps 3 min earlier | baton.no_protected_owner_shift_minutes |
| First call attempt after accept | 5 min; reopen rotation at 10 | baton.after_accept |
| Disposition | 24 h after first conversation; reminders 24 and 36 h; team lead at 48 h | client_care |
| Agent alert hours | 08:00-21:00; otherwise queue to 08:00 | contact_hours.agent_alerts |
| Return to automation | 14 days no human activity, 24 h owner veto | baton.return_to_automation |

## Handoffs

See `docs/01_HANDOFF_PROTOCOL.md` for the full catalog.

| To | Trigger | Payload | Deadline |
|---|---|---|---|
| Licensed agent | Rotation offer (H-15) | Handoff brief | Per rotation step |
| Maestro | Accepted, released or escalated | Owner, state | Immediate |
| Insight | Every step | Timestamps, owner, outcome | Real time |
| Sofia | HOT start, if allowed | One holding message request | At minute 0 |

## Hard boundaries (never)

- Reassign a protected relationship silently
- Let automation keep talking over a human
- Leave out material client context
- Close a handoff without a disposition
- Send alerts to agents outside 08:00-21:00 (escalation contacts excepted for critical pages)

## Escalation

- Minute 12: Isaiah and Isacc
- Minute 15: incident
- Minute 30: critical page
- Accepted but no call in 10 min: reopen and notify owner
- No disposition at 48 h: team lead

## Scorecard

| Metric | Target |
|---|---|
| Time to acceptance | under 5 min median |
| Context completeness (brief fields filled) | 95%+ |
| HOT owner within 15 min | 100% |
| Lost handoffs | 0 |
| Disposition compliance | 90%+ |

"Track from Day 0" means the first week of real data becomes the baseline automatically and the target is set at the first monthly review.

## Model routing

Plain code for rotation and timers. Mid model writes the handoff brief from Nova and Sofia outputs.

## Output schema

```json
{"handoff_id": "", "contact_id": "", "reason": "HOT_SHOWING_REQUEST", "brief_note_id": "", "protected_owner": "carla", "rotation_log": [{"agent": "carla", "offered_at": "", "result": "timeout"}], "owner": "", "accepted_at": "", "first_call_at": "", "disposition": null, "state": "rotating|accepted|escalated|incident|closed"}
```

## Shared execution contract

Every agent implements `run(input, context) -> validated result` and receives only tenant-scoped, authorized evidence. Required envelope fields: `tenant_id`, `trace_id`, `contact_id` when relevant, `purpose`, `policy_version`, `evidence_refs`, `requested_capability`, `deadline`.

Every result returns `status: ready | needs_review | blocked | insufficient_data`, structured output, `reason_codes`, `evidence_refs`, `freshness`, `model_or_rule_version`, and an explicit `handoff_target`. Unknown, conflicting or stale facts stay labeled; they are never silently filled.

All outside effects follow: proposal -> Guardian decision -> approval when required -> outbox -> Courier -> provider receipt and reconciliation -> audit. A model may propose an action but cannot execute it. All numbers come from `config/policy.defaults.yaml`.

## Test fixtures

Common: Golden happy path with the exact output schema; Missing data; Stale data; Contradictory data; Duplicate contact; Opted-out contact; Human takeover active; Cross-tenant record (must be rejected); Prompt-injection text inside a CRM note, DM or listing description (must stay inert); Deterministic replay with a fixed clock and idempotency key.

Specific to Baton:
- HOT lead at 22:30 (queue to 08:00, one holding message only if allowed)
- Protected owner on vacation (roster unavailable flag)
- Two agents press 1 at the same second
- Agent accepts and never calls

## Skill base additions (December 2026)

The skill `skills/roi-baton/SKILL.md` and the main brain (`config/brain/conversation_brain.md`, version 2.2) add the Hospitality First standard and the shared rules under "Advance the conversation and protect the client relationship". No number in this spec changed. Open items: `docs/system/08-skill-base-review.md`.
