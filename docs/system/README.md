# ROI AI Workforce: System Docs

The source of truth for how ROI's agents think, route, send, get measured, and improve.
Drop this folder into the repo root (or `/docs-system`) and point the build chat at `CLAUDE.md`.

## Layout

```
CLAUDE.md                     ← instructions for whoever (human or Claude) builds from this
docs/
  01-architecture.md          ← two teams, how the pieces fit
  02-model-routing.md         ← tiers, defaults, "only use Fable when…"
  03-cost-model.md            ← real per-text costs, budgets, explore/exploit
  04-crm-sending.md           ← how texts actually go out per CRM (FUB, BoldTrail, Lofty)
  05-compliance-and-onboarding.md ← disclosure, consent, Texas SB 140, what a waiver can't cover
  06-oversight-team.md        ← Monitor, Ledger, Coach + guardrails on self-improvement
  07-skills-strategy.md       ← tools vs skills vs agents vs brains vs config
brains/
  nepq-lead-brain.md          ← shared doctrine for every lead-facing agent
agents/                       ← one system prompt per agent
  orchestrator.md  census.md  sofia.md  outreach.md
  monitor.md  ledger.md  coach.md
skills/                       ← Claude Agent Skills (SKILL.md format), loaded on demand
  crm-census-analysis/  nepq-message-drafting/  compliance-gate/
  crm-send-router/  ops-report/
config/
  routing.yaml                ← tiers, prices, global guardrails
  agents/sofia.yaml           ← example per-agent config
db/
  schema.sql                  ← agent_calls, prompt_versions, experiments, consent
```

## The five layers (who does what)

| Layer | What it is | Example | Who may change it |
|---|---|---|---|
| **MCP tools** | Actions (the hands) | `send_communication`, `crm_search` | Engineers |
| **Skills** | Procedures/playbooks loaded when needed | `nepq-message-drafting` | Coach (via experiment) + Chato |
| **Agents** | Role + identity prompts | `sofia.md` | Coach proposes, Chato approves |
| **Brains** | Shared doctrine many agents follow | `nepq-lead-brain.md` | Chato only |
| **Config** | Numbers and knobs | `routing.yaml` | Ledger/Monitor propose, Chato approves; hard caps auto-enforce |

## Status markers
- `TODO:` needs a decision or info from Chato
- `VERIFY:` a fact to re-check before launch (prices, API behavior, law)
- `EDIT:` a tunable value

## Where this lives in the repo (ROI monorepo)

| Spec item | Built as |
|---|---|
| `call_model()` + `agent_calls` | `workforce/src/roi/routing.py`, table `workforce.agent_calls` (00016) |
| `config/routing.yaml`, `config/agents/*.yaml` | `config/routing.yaml`, `config/agents/` (loaded into the policy as `routing` and `agents`) |
| `db/schema.sql` | `supabase/migrations/00016_workforce_oversight.sql` (team_id is `organization_id`, the team slug) |
| compliance-gate | `workforce/src/roi/agents/compliance.py`, run by Guardian on every lead text |
| crm-send-router | `workforce/src/roi/send_router.py` (lofty_native, fub_automation, twilio_branded) |
| Census labels + Outreach List | `workforce/src/roi/agents/census_labels.py` |
| Orchestrator | `workforce/src/roi/agents/orchestrator.py` |
| Ledger, Monitor, Coach | `workforce/src/roi/agents/oversight.py` |
| prompt_versions | `workforce/src/roi/versions.py` (`roi versions seed`) |
| Skills | `skills/<name>/SKILL.md` |

Roy (formerly Jarvis) is the agent's assistant in the app and the team's setup guide.
