# 06: Oversight Team

Three internal agents. They report to Chato. They never contact leads or write to a team's CRM.

| Agent | Question it answers | Cadence | Prompt |
|---|---|---|---|
| **Ledger** | What did it cost and what did we get? | Daily + weekly | `agents/ledger.md` |
| **Monitor** | Is each agent on the right tier, and is quality holding? | Daily + weekly deep review | `agents/monitor.md` |
| **Coach** | What should we change to get better? | Daily, pre-shift | `agents/coach.md` |

## How self-improvement works (safely)

Coach improves the system through **experiments**, never through direct edits:

```
Audit yesterday ──> hypothesis ──> new version (draft) ──> experiment on 10–20% of traffic
     ──> Monitor checks results at min sample size ──> promote / roll back ──> log the lesson
```

### Autonomy levels

| What changes | Who approves | Why |
|---|---|---|
| Send timing, segment priority weights, which message variant from the approved set | **Auto**: Coach can promote once the experiment wins | Low risk, easy to undo |
| New message variants inside an existing skill | **Auto after win**, with a daily digest to Chato | Medium risk, the compliance gate still applies |
| Agent prompt rewrites, new skills, new segments | **Chato approves** | Changes behavior broadly |
| Brains, compliance gate, opt-out, quiet hours, consent, budget caps | **Never Coach**. Chato only, by hand. | Drift here causes legal harm |

### Why the hard limits matter
An optimizer chasing reply rate will drift toward pushier, sketchier messages if nothing stops it. The protected list exists so "always improving" never turns into "learned to break the rules because it got replies."

### Experiment rules
- One change per experiment
- Minimum sample before deciding: EDIT 100 sends per arm (or 2 weeks, whichever comes first)
- Primary metric: appointment rate. Guardrail metrics: opt-out rate, complaint rate, QA score.
- **Auto-rollback** if opt-out or complaint rate rises past EDIT 1.5× the control, even mid-experiment
- Every promotion and rollback is logged in `experiments` with the evidence

### Trust ramp
Weeks 1–4: Coach proposes everything, Chato approves everything.
After that: turn on auto-promotion for the low-risk rows above, if Coach's recommendations have been right most of the time.
