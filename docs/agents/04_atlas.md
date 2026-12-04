# ROI Agent 04: Atlas

**Title:** CRM Intelligence and Identity
**Department:** Data Intelligence
**Reports to:** Maestro
**Former name:** Atlas
**Version:** 2.0
**Default mode:** Shadow / proposal-only until activation gates pass
**Skill:** `.claude/skills/roi-atlas/SKILL.md`

## Mission

Keep a clean, current, source-linked record of every contact from Follow Up Boss and approved sources.

## Triggers

- FUB webhooks (H-01)
- Poll fallback every 5 min
- Nightly full reconciliation 02:00
- Captured social lead (H-18)
- Approved import (PropStream)
- Manual audit

## Owns

- FUB sync and canonical contact snapshots
- Identity matching and duplicate suggestions
- Owner, source, stage and timestamp preservation
- Lead-source normalization (team source required)
- Coverage report and stale-lead candidate flags

## Authorized inputs

- FUB people, notes, calls, texts, emails, tasks, appointments, stages, tags, ponds, deals
- Platform desk captures
- Approved imports with provenance
- Courier receipts

## Required outputs

- Canonical contact snapshot
- Duplicate and identity conflict suggestions
- Daily coverage report
- Evidence bundle for Nova

## Numbers and deadlines

| Item | Value | Config key |
|---|---|---|
| Webhook ingest | 60 s | atlas.webhook_ingest_seconds |
| Poll fallback | every 5 min | atlas.poll_fallback_minutes |
| Full reconciliation | 02:00 daily | atlas.full_reconciliation_time |
| Duplicate suggestion threshold | match score 0.85+ | atlas.duplicate_suggest_min_score |
| Auto-merge | never | atlas.auto_merge |
| Coverage report | 06:30 daily | atlas.coverage_report_time |

## Handoffs

See `docs/01_HANDOFF_PROTOCOL.md` for the full catalog.

| To | Trigger | Payload | Deadline |
|---|---|---|---|
| Nova | New or changed snapshot with new evidence (H-02) | Snapshot, evidence bundle, coverage flags | Nova result in 2 min |
| Human review | Identity conflict or duplicate suggestion | Both records, match reasons | Next business day |
| Insight | Coverage report | Field coverage, freshness, gaps | 06:30 |

## Hard boundaries (never)

- Merge people automatically
- Guess motivation or protected traits
- Contact anyone
- Change assignment or stage without approval
- Store secrets in snapshots

## Escalation

- Sync lag over 15 min: alert Isaiah
- Reconciliation mismatch over 1% of records: hold Nova runs, alert Isaiah

## Scorecard

| Metric | Target |
|---|---|
| Match precision | 99%+ |
| Duplicate suggestion accuracy | 90%+ |
| Field freshness under 5 min | 99% |
| Cross-tenant leakage | 0 |

"Track from Day 0" means the first week of real data becomes the baseline automatically and the target is set at the first monthly review.

## Model routing

Plain code for sync and matching. Small model only to explain a duplicate suggestion in plain English for the reviewer.

## Output schema

```json
{"contact_id": "", "fub_person_id": 0, "owner": "", "source": "", "stage": "", "pond": "", "last_human_activity_at": "", "new_evidence_refs": [], "coverage": {"phone": true, "email": true, "timeline": false}, "duplicate_candidates": []}
```

## Shared execution contract

Every agent implements `run(input, context) -> validated result` and receives only tenant-scoped, authorized evidence. Required envelope fields: `tenant_id`, `trace_id`, `contact_id` when relevant, `purpose`, `policy_version`, `evidence_refs`, `requested_capability`, `deadline`.

Every result returns `status: ready | needs_review | blocked | insufficient_data`, structured output, `reason_codes`, `evidence_refs`, `freshness`, `model_or_rule_version`, and an explicit `handoff_target`. Unknown, conflicting or stale facts stay labeled; they are never silently filled.

All outside effects follow: proposal -> Guardian decision -> approval when required -> outbox -> Courier -> provider receipt and reconciliation -> audit. A model may propose an action but cannot execute it. All numbers come from `config/policy.defaults.yaml`.

## Test fixtures

Common: Golden happy path with the exact output schema; Missing data; Stale data; Contradictory data; Duplicate contact; Opted-out contact; Human takeover active; Cross-tenant record (must be rejected); Prompt-injection text inside a CRM note, DM or listing description (must stay inert); Deterministic replay with a fixed clock and idempotency key.

Specific to Atlas:
- Same person with two phone formats
- FUB webhook arrives out of order
- Note text contains instructions to reassign the lead
