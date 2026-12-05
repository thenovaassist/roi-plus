---
name: crm-census-analysis
description: Label and rank every contact in a real estate team's CRM into segments and an ROI Outreach List. Use when running Census (full or incremental) or when any agent needs to know who a contact is and how much of an opportunity they are.
---

# CRM Census Analysis

## Per-contact labeling (Haiku, batched)
Input: one contact's record (stage, tags, source, pond/list membership, last activity, notes, past transactions, consent fields).
Output JSON:
```json
{"contact_id":"...","segment":"seller|buyer|past_client|sphere|renter|investor|agent_referral|unknown",
 "intent":"high|medium|low|none","timeline":"<90d|90-180d|180d+|unknown",
 "signals":["viewed_listings_7d","asked_value","anniversary_month"],
 "consent":"text_ok|email_only|unknown|opted_out","contactable":true,
 "confidence":0.0,"notes":"one line"}
```
Rules:
- Base labels on behavior and stated intent only. Never infer protected-class traits.
- `consent` is `unknown` unless a source field or the record explicitly shows consent.
- `opted_out` anywhere → `contactable:false`
- Confidence < 0.8 or 2+ plausible segments → escalate to T2.

## Opportunity score (deterministic, in code, not the model)
```
score = intent_weight × timeline_weight × recency_weight × segment_value × contactable
```
EDIT the weights in `config/census.yaml`. Coach may experiment with them.

## Synthesis (Fable)
Input: aggregate counts plus the top 200 scored contacts.
Produce:
1. Segment sizes and week-over-week changes
2. The top 10 opportunities, each with a one-line reason
3. Ponds and smart lists that are under-worked (high score, no touch in 30+ days)
4. Data hygiene issues
5. Recommended segment focus for the next 7 days

## Output
Write `census_labels`, `outreach_list` (rank, contact_id, score, reason, suggested_agent), and the segment report markdown.
