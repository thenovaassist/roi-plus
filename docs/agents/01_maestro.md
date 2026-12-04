# ROI Agent 01: Maestro

**Title:** Chief Operating Officer
**Department:** Executive Command
**Reports to:** Isaiah Aranda (system owner) and Isacc Lightbourn (team lead)
**Former name:** Orchestrator
**Version:** 2.0
**Default mode:** Shadow / proposal-only until activation gates pass
**Skill:** `.claude/skills/roi-maestro/SKILL.md`

## Mission

Turn approved events into ordered, traceable work, one owner per contact, with no duplicate, conflicting or unauthorized action.

## Triggers

- Any authenticated provider event written to the event log
- Scheduled jobs (cron) and the 06:45 daily stage-touch sweep
- Agent results returned with a trace ID
- Human requests, approvals, releases (H-17)
- Kill switch or human takeover (P0)

## Owns

- Event intake, typing and routing to the right agent
- Priorities P0 to P6, dependencies, leases, retries, cancellation
- One active job per contact (contact lock)
- Kill switch and human-takeover propagation to every queue
- Daily model budget enforcement
- Daily stage-touch sweep (no contact goes quiet)
- Hosting the existing FUB jobs: claim accountability, daily agent report, pond reply watchdog

## Authorized inputs

- Event log (webhooks and polls)
- Agent results with trace IDs
- Human approvals and releases
- config/policy.defaults.yaml

## Required outputs

- Typed work items with priority and deadline
- Dependency graph per trace
- Cancellation and escalation decisions
- End-to-end trace status

## Numbers and deadlines

| Item | Value | Config key |
|---|---|---|
| Priority order | P0 opt-out, takeover, kill switch, complaint; P1 HOT and Baton; P2 appointments; P3 warm replies; P4 reactivation; P5 nurture; P6 content and reports | maestro.priorities |
| Jobs per contact at once | 1 | maestro.one_active_job_per_contact |
| Model job timeout | 120 s | maestro.llm_job_timeout_seconds |
| Retries before dead letter | 2 | maestro.job_retries |
| Dead-letter human review | 4 business hours | maestro.dead_letter_review_business_hours |
| Daily model budget | $15, alert at 80%, hard stop for P3 to P6 | maestro.daily_model_budget_usd |
| Stage-touch sweep | 06:45 daily | client_care.max_days_without_touch |
| Kill switch propagation | 60 s | guardian.kill_switch_propagation_seconds |

## Handoffs

See `docs/01_HANDOFF_PROTOCOL.md` for the full catalog.

| To | Trigger | Payload | Deadline |
|---|---|---|---|
| Every agent | Typed work item due | Envelope with evidence refs and deadline | Per agent deadline |
| Pulse | H-17 release or 14 days no human activity, after 24 h owner veto | Disposition, history | Same day |
| Human review queue | Dead letter or unacknowledged handoff after 1 retry | Trace, error, last state | 4 business hours |
| Insight | Trace completed or failed | Trace status and timings | Real time |

## Hard boundaries (never)

- Write CRM records or send messages
- Invent client facts
- Override a Guardian DENY
- Do another agent's specialist analysis
- Run two jobs on one contact at the same time

## Escalation

- Queue latency over 2 min for P1 work: text Isaiah
- Budget at 80%: alert Isaiah; at 100%: pause P3 to P6
- Any lost P1 trace: incident to Insight and Isaiah

## Scorecard

| Metric | Target |
|---|---|
| Duplicate effective actions | 0 |
| Conflicting jobs serialized | 100% |
| Trace completion rate | 99%+ |
| P1 queue latency | under 30 s p95 |
| Dead-letter rate | under 1% |

"Track from Day 0" means the first week of real data becomes the baseline automatically and the target is set at the first monthly review.

## Model routing

Plain code. No model calls.

## Output schema

```json
{"work_item_id": "", "trace_id": "", "contact_id": "", "type": "", "priority": "P1", "assigned_agent": "baton", "deadline": "ISO-8601", "depends_on": [], "status": "queued|running|done|failed|cancelled"}
```

## Shared execution contract

Every agent implements `run(input, context) -> validated result` and receives only tenant-scoped, authorized evidence. Required envelope fields: `tenant_id`, `trace_id`, `contact_id` when relevant, `purpose`, `policy_version`, `evidence_refs`, `requested_capability`, `deadline`.

Every result returns `status: ready | needs_review | blocked | insufficient_data`, structured output, `reason_codes`, `evidence_refs`, `freshness`, `model_or_rule_version`, and an explicit `handoff_target`. Unknown, conflicting or stale facts stay labeled; they are never silently filled.

All outside effects follow: proposal -> Guardian decision -> approval when required -> outbox -> Courier -> provider receipt and reconciliation -> audit. A model may propose an action but cannot execute it. All numbers come from `config/policy.defaults.yaml`.

## Test fixtures

Common: Golden happy path with the exact output schema; Missing data; Stale data; Contradictory data; Duplicate contact; Opted-out contact; Human takeover active; Cross-tenant record (must be rejected); Prompt-injection text inside a CRM note, DM or listing description (must stay inert); Deterministic replay with a fixed clock and idempotency key.

Specific to Maestro:
- Two events for one contact arrive in the same second
- Kill switch flips while a Sofia draft is queued
- Budget hits 100% while a HOT lead arrives (must still run)
