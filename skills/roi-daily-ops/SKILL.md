---
name: roi-daily-ops
description: "Check on a running ROI Workforce and handle the day's human tasks: health, the review queue, reports, experiment approvals, and the kill switch. Use when asked how ROI is doing, what needs approval, why something didn't send, or to stop it."
---

# ROI daily operations

## Morning check (read-only)
1. `roi --tenant <slug> doctor` : anything new in WARN or FAIL?
2. `roi plan` : today's plan. A "reduced plan" means Census is stale; run `roi census labels`.
3. `roi queue` : drafts waiting for a person. Read each with its reason code; a person approves, never you.
4. `roi ledger` and `roi monitor` : cost, alerts, tier flags. `roi outreach report` for what Sofia did.

## Why didn't it send?
`roi trace <contact_id>` shows every decision. Common reason codes: `NO_SMS_CONSENT` (draft goes to the agent),
`OUTSIDE_CONTACT_HOURS`, `UNANSWERED_CAP` (2 unanswered in 7 days), `OPTED_OUT_GLOBAL`, `NUMBER_PAUSED`,
`NUMBER_DAILY_CAP`, `COMPLIANCE_REVIEW_BLOCK` (the fix hint is in compliance_decisions), `shadow_sent` (shadow mode).
Never work around a reason code. Explain it and say what a person can change.

## Approvals (only with the person's name on record)
- Campaigns: `roi census approve --campaign NAME --by "Name"`
- Experiments: `roi experiments list`, then `start|promote|stop ID --by "Name"`
- Prompt versions: `roi versions activate ID --by "Name"` (brains and the compliance gate: Chato only)

## Stop everything
`roi kill on` stops every outside action for the team at once (`--all-teams` for every team). `roi kill off` resumes.
Use it first and investigate second when texts look wrong, opt-outs spike, or a CRM is being written to unexpectedly.
