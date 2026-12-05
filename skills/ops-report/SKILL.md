---
name: ops-report
description: Produce Ledger's daily summary or weekly rundown for Chato covering cost, output, unit economics, alerts, and recommendations. Use for any cost/performance report on the ROI Workforce.
---

# Ops Report

## Daily (only if something needs attention)
```
ROI DAILY · [date]
Spend $__ (7-day avg $__) · Fable __% · Msgs __ · Replies __ · Appts __ · $/appt __
⚠ [alert] → [what happened] → [what the system did / what you need to decide]
```
If nothing is flagged: `ROI DAILY · [date] · All clear · $__ · __ appts`

## Weekly
```
ROI WORKFORCE · WEEK OF [date]

TOTALS
Spend $__ (vs last wk __%) · Fable share __%
Messages __ · Replies __ (__%) · Appointments __ · Cost/appt $__

BY TEAM
team | spend | appts | $/appt | budget used | opt-out %

BY AGENT
agent | tier mix | spend | output | $/result | QA | trend ↑↓

ESCALATIONS
total __ · top reasons __ · Monitor verdict: worth it? __

EXPERIMENTS (from Coach)
running __ · promoted __ · rolled back __ · biggest win __

ALERTS
- ...

NEEDS YOUR APPROVAL
1. [change] · evidence · cost impact · confidence
```

## Rules
Every number has a comparison. Round money to cents and rates to 1 decimal. Lead with the biggest problem, not the biggest win.
