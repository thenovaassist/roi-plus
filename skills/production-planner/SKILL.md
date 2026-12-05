---
name: production-planner
description: Work backward from a closing goal to the appointments and conversations needed, by lead source, and name the funnel stage with the most room to improve. Use when a production goal is set, at the monthly review, or when a lead source's conversion rates change materially. Run by Insight.
---

# Production Planner

Load `roi-shared-contract` first. Numbers come from the record and from config; this skill never invents a rate.

- **Outcome:** activity targets an agent or team can act on, with the assumptions shown.
- **Trigger:** a goal is set or changed; the monthly review; a lead source's conversion moves beyond the threshold in config.
- **Inputs:** closing goal and date range; actual funnel counts by stage (conversation, appointment set, appointment held, agreement, closing) and by lead source. Stage definitions are Insight's and stay the same between reviews.
- **Playbook:**
  1. Compute each stage's conversion from the team's own record, by lead source where there is enough history.
  2. Where history is thin, use the default in config and label it an assumption.
  3. Work backward from closings to appointments held, appointments set and conversations, per week and per day.
  4. Name the stage with the largest gap between actual and plan.
- **Output:**
```json
{"goal": {"closings": 0, "period": ""}, "targets": {"conversations_per_day": 0, "appointments_set_per_week": 0, "appointments_held_per_week": 0}, "assumptions": [{"stage": "", "rate": 0.0, "basis": "team_record|config_default", "sample": 0}], "largest_opportunity": {"stage": "", "actual": 0.0, "plan": 0.0}, "coverage_gaps": []}
```
- **Handoff:** the team lead owns the targets. Insight reviews actuals against the plan at the next monthly review. A changed team standard is a config change a person approves (through Roy), never automatic.
- **Measure:** actual activity and conversion against plan; targets are updated only when results support a different estimate.
- **Example:** goal of 24 closings in 12 months; record shows 50% of held appointments sign and 80% of signed close, so 60 held appointments, about 5 a month; flagged assumption: conversation-to-appointment rate has only 3 weeks of data.

## Never
- Present an assumption as a measured rate.
- Count appointments set as held, or drafts as conversations.
- Change `team_standards`, lead routing or the roster.
