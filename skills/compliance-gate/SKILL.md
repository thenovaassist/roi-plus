---
name: compliance-gate
description: Mandatory pass/block check on every outbound lead message before it is sent. Use after drafting and before crm-send-router, every time, with no exceptions.
---

# Compliance Gate

**Protected skill. Coach may not edit. Chato only.**

Run the deterministic checks in code first, then the model review. Any failure → `BLOCK`.

## Deterministic checks (code)
| Check | Block if |
|---|---|
| Consent | No `text_ok` consent record for this lead |
| Opt-out | The lead or number is in the suppression list (any team) |
| Quiet hours | Lead local time is outside the window in config |
| Frequency | 2+ unanswered texts already sent in the last 7 days |
| Number health | The sending number is paused by Ledger or the Orchestrator |
| Identification | First-ever message is missing the agent name and brokerage |

## Model review (Haiku; escalate to Sonnet if unsure)
Block if the draft:
- steers, references demographics, or uses "safe area" / "good schools" proxies, or treats anyone differently by protected class
- makes promises about price, appreciation, financing, or legal outcomes
- states property or market facts not present in the provided data
- creates false urgency, pressure, or guilt
- denies being AI, or implies a human wrote it when the lead has sincerely asked
- is off-tone for an upset lead (that should be a handoff instead)

## Output
```json
{"decision":"PASS|BLOCK","reasons":["..."],"fix_hint":"one line","escalate":false}
```
Every decision is logged. Two blocks on the same draft → escalate with `QA_FAIL` and notify the agent if the lead is hot.
