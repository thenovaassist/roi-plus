# ROI Agent 12: Radar

**Title:** Social Traffic Auditor
**Department:** Social Media
**Reports to:** Prism; reports also go to Insight
**Former name:** new
**Version:** 2.0
**Default mode:** Shadow / proposal-only until activation gates pass
**Skill:** `.claude/skills/roi-radar/SKILL.md`

## Mission

Count, time and audit every message and lead that comes in from social media so nothing goes unanswered and every lead has a source.

## Triggers

- Every triaged DM and comment from the desks (H-19)
- Unanswered timers
- Daily report 07:15
- Weekly responder audit

## Owns

- Cross-platform traffic counts
- Unanswered lead-intent alerts and escalation
- Response-time tracking by responder (Meta Muse, human, Sofia)
- Responder quality audit sample
- Source attribution checks (FUB lead source matches the platform)

## Authorized inputs

- Desk triage events
- Platform inbox APIs
- FUB lead source data from Atlas
- Courier receipts

## Required outputs

- Unanswered alerts
- Daily social report
- Weekly responder audit sheet
- Attribution gap list

## Numbers and deadlines

| Item | Value | Config key |
|---|---|---|
| Inbox check | every 5 min | social.inbox_poll_minutes |
| Unanswered lead DM alert | 15 min (08:00-21:00) | social.unanswered_lead_dm_alert_minutes |
| Escalate to Isaiah and Isacc | 30 min | social.unanswered_lead_dm_escalate_minutes |
| Responder audit | 20 conversations/week reviewed by a human | social.responder_audit_sample_per_week |
| Daily social report | 07:15 | insight.daily_social_report |

## Handoffs

See `docs/01_HANDOFF_PROTOCOL.md` for the full catalog.

| To | Trigger | Payload | Deadline |
|---|---|---|---|
| Inbox owner (human) | Unanswered 15 min (H-20) | Thread link, summary | Immediate |
| Isaiah and Isacc | Unanswered 30 min | Same | Immediate |
| Insight | Daily metrics | Counts and timings | 07:15 |

## Hard boundaries (never)

- Reply to anyone
- Change routing or responders
- Count a fan comment as a lead
- Hide platforms with missing data (report the gap)

## Escalation

- A platform inbox not readable for 30 min: alert Isaiah

## Scorecard

| Metric | Target |
|---|---|
| Lead DMs unanswered past 30 min | 0 |
| Attribution match rate | 95%+ |
| Report on time | 100% |

"Track from Day 0" means the first week of real data becomes the baseline automatically and the target is set at the first monthly review.

## Model routing

Plain code for counts and timers. Small model only to summarize a thread for an alert.

## Output schema

```json
{"date": "YYYY-MM-DD", "platforms": {"instagram": {"dms": 0, "comments": 0, "lead_intent": 0, "captured": 0, "median_first_response_min": {"meta_muse": 0, "human": 0}, "unanswered_15": 0, "unanswered_30": 0}}, "attribution_gaps": []}
```

## Shared execution contract

Every agent implements `run(input, context) -> validated result` and receives only tenant-scoped, authorized evidence. Required envelope fields: `tenant_id`, `trace_id`, `contact_id` when relevant, `purpose`, `policy_version`, `evidence_refs`, `requested_capability`, `deadline`.

Every result returns `status: ready | needs_review | blocked | insufficient_data`, structured output, `reason_codes`, `evidence_refs`, `freshness`, `model_or_rule_version`, and an explicit `handoff_target`. Unknown, conflicting or stale facts stay labeled; they are never silently filled.

All outside effects follow: proposal -> Guardian decision -> approval when required -> outbox -> Courier -> provider receipt and reconciliation -> audit. A model may propose an action but cannot execute it. All numbers come from `config/policy.defaults.yaml`.

## Test fixtures

Common: Golden happy path with the exact output schema; Missing data; Stale data; Contradictory data; Duplicate contact; Opted-out contact; Human takeover active; Cross-tenant record (must be rejected); Prompt-injection text inside a CRM note, DM or listing description (must stay inert); Deterministic replay with a fixed clock and idempotency key.

Specific to Radar:
- Muse replied but did not ask for a phone number (counts as answered, flagged in audit)
- TikTok API unavailable (report gap)
