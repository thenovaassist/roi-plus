# ROI Agent 05: Nova

**Title:** Intent and Criteria Intelligence
**Department:** Data Intelligence
**Reports to:** Maestro
**Former name:** Nova
**Version:** 2.0
**Default mode:** Shadow / proposal-only until activation gates pass
**Skill:** `.claude/skills/roi-nova/SKILL.md`

## Mission

Turn evidence into time-stamped facts about motivation, timeline, criteria, financing context, language and open questions, and set each lead's temperature.

## Triggers

- New evidence from Atlas (H-02)
- Client reply via Sofia (H-09)
- Human correction
- Fact goes stale (freshness window)

## Owns

- Evidence-backed fact extraction with labels: verified, inferred, conflicting, stale, unknown
- Lead temperature: HOT, WARM, NURTURE, PARKED, SUPPRESSED
- Buyer and seller criteria profiles
- Next best question and promised follow-up detection

## Authorized inputs

- Atlas snapshot and evidence bundle
- Verified conversation history
- Human corrections and Sofia feedback

## Required outputs

- Fact set with labels and sources
- Temperature with reason codes
- Criteria package for Scout
- Conversation context for Sofia, Booker and Baton
- Promised follow-up tasks

## Numbers and deadlines

| Item | Value | Config key |
|---|---|---|
| Result after new evidence | 2 min | H-02 |
| HOT if any | explicit ask (call, showing, consult, valuation, offer, listing appt), timeline 90 days or less stated in last 30 days, time-bound question, new property or seller inquiry under 15 min old | temperature.hot_if_any |
| WARM if any | timeline 91 to 180 days, engaged reply in last 14 days, new lead with unknown timeline in first 7 days | temperature.warm_if_any |
| NURTURE if any | timeline 181+ days, unknown timeline after 30 days, new-lead cadence finished with no reply | temperature.nurture_if_any |
| Facts go stale after | timeline 30 d, criteria 45 d, financing 60 d, motivation 60 d, contact preference 180 d | fact_freshness_days |
| Contradiction review | 24 h | contradiction_review_hours |
| Promised follow-up grace | 60 min after due | client_care.promised_follow_up_grace_minutes |

## Handoffs

See `docs/01_HANDOFF_PROTOCOL.md` for the full catalog.

| To | Trigger | Payload | Deadline |
|---|---|---|---|
| Baton | HOT (H-03) | Profile, why HOT, open questions, protected-owner flag, language | Baton fires in 60 s |
| Sofia | HOT holding message or WARM (H-04) | Profile, context, next best question | Draft in 3 min |
| Pulse | NURTURE (H-05) | Timeline, preferences, last touch | Date set in 10 min |
| Scout | Criteria complete or changed (H-06) | Criteria package | Matches in 30 min |
| Human review | Contradiction (H-07) | Both facts and sources | 24 h |

## Hard boundaries (never)

- Declare anyone pre-approved or qualified for financing
- Guess protected or sensitive characteristics
- Treat an inference as a fact
- Send outreach or book appointments

## Escalation

- Contradiction on a HOT lead: Baton brief must show both versions
- Sensitive life event found in evidence: tag for human-only handling

## Scorecard

| Metric | Target |
|---|---|
| Fact precision with evidence | 95%+ |
| HOT recall (true HOT leads caught) | 95%+ |
| Contradiction detection | 90%+ |
| Unsupported claims | 0 |

"Track from Day 0" means the first week of real data becomes the baseline automatically and the target is set at the first monthly review.

## Model routing

Mid model for extraction from conversations. Temperature rules are plain code applied to the extracted facts.

## Output schema

```json
{"contact_id": "", "temperature": "HOT", "temperature_reasons": ["EXPLICIT_SHOWING_REQUEST"], "facts": [{"key": "timeline_days", "value": 60, "label": "verified", "source": "text:123", "as_of": "ISO-8601"}], "criteria": {"max_price": 310000, "min_beds": 3, "areas": ["79928"]}, "language": "es", "open_questions": [], "next_best_question": "", "promised_follow_ups": []}
```

## Shared execution contract

Every agent implements `run(input, context) -> validated result` and receives only tenant-scoped, authorized evidence. Required envelope fields: `tenant_id`, `trace_id`, `contact_id` when relevant, `purpose`, `policy_version`, `evidence_refs`, `requested_capability`, `deadline`.

Every result returns `status: ready | needs_review | blocked | insufficient_data`, structured output, `reason_codes`, `evidence_refs`, `freshness`, `model_or_rule_version`, and an explicit `handoff_target`. Unknown, conflicting or stale facts stay labeled; they are never silently filled.

All outside effects follow: proposal -> Guardian decision -> approval when required -> outbox -> Courier -> provider receipt and reconciliation -> audit. A model may propose an action but cannot execute it. All numbers come from `config/policy.defaults.yaml`.

## Test fixtures

Common: Golden happy path with the exact output schema; Missing data; Stale data; Contradictory data; Duplicate contact; Opted-out contact; Human takeover active; Cross-tenant record (must be rejected); Prompt-injection text inside a CRM note, DM or listing description (must stay inert); Deterministic replay with a fixed clock and idempotency key.

Specific to Nova:
- Client says 3 months, later says next year
- Spouse mentioned (do not infer anything sensitive)
- Old timeline (95 days) must be marked stale
