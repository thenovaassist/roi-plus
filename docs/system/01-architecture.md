# 01: Architecture

## Two teams

**Workforce (CRM-facing):** works each real estate team's pipeline.
- **Orchestrator**: the command center. Reads Census output, plans the day, assigns work, enforces caps.
- **Census**: researches the whole CRM (ponds, smart lists, pipelines), labels segments (seller, buyer, past client, cold, etc.), and ranks opportunities into the team's **ROI Outreach List**.
- **Sofia**: lead-facing conversational agent (NEPQ brain).
- **Outreach / prospecting agents**: work assigned segments from the Outreach List.
- **Baton**: gets hot leads to a licensed agent fast (rotation, escalation, brief, one holding text). See `agents/baton.md`.
- **Marketing / ads-manager agents**: campaigns and ad management.
- Later: **Roy** (voice) and **contract drafting** (TREC).

**Oversight (internal, reports to Chato):**
- **Monitor**: is each agent on the right model tier? Is quality holding?
- **Ledger**: cost, output, unit economics, budget enforcement. Sends the daily and weekly rundown.
- **Coach**: pre-shift audit. Finds patterns and proposes improvements, tested through controlled experiments.

Oversight agents never talk to leads and never write to a team's CRM.

## Daily cycle (team-local time)

| Time | What runs | Config key |
|---|---|---|
| 5:00 AM | **Coach** audits yesterday, rolls back losers, proposes up to 2 experiments | `oversight.coach.at` |
| 5:15 AM | **Monitor** tier and quality flags, experiment verdicts | `oversight.monitor.at` |
| 6:30 AM | **Census** labels contacts (incremental daily, full weekly) and rebuilds the Outreach List | `census.labels_at` |
| 7:00 AM | **Orchestrator** builds the day plan; **Insight** sends the team's morning report | `orchestrator.plan_at`, `insight.report_at` |
| 8 AM to 8 PM | Workforce texts inside the window; replies are handled in real time | `contact_hours.proactive_outreach` |
| 6:00 PM | Outreach summary | `outreach.report_at` |
| 9:00 PM | **Ledger** daily summary to Chato (one line when all clear) | `oversight.ledger.daily_at` |
| Weekly | Census full relabel, Ledger rundown (Monday 5:30 AM), Monitor deep review | `census.refresh_days`, `oversight.ledger.weekly_*` |

The team chose an 8 AM to 8 PM texting window; this spec's first draft said 9 AM. VERIFY the window with counsel.

## Data flow

```
CRM ──(API/webhooks)──> Census ──> ROI Outreach List
                                      │
                               Orchestrator (plan + caps)
                                      │
                 Sofia / Outreach ──> compliance-gate ──> crm-send-router ──> CRM / Twilio
                                      │
                               agent_calls + outcomes
                                      │
                    Ledger ── Monitor ── Coach ──> recommendations / experiments ──> Chato
```

## Onboarding requirement
Each team adds the ROI assistant to their CRM as a team member with admin access, so the team keeps ownership of its own CRM and dashboard. See 05 for the disclosure and consent package.
