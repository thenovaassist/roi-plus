# 02: Model Routing

## Tiers

| Tier | Model string | Use for |
|---|---|---|
| T1 | `claude-fable-5-2` | Low-volume, high-stakes reasoning |
| T1 fallback | `claude-opus-5-5` | Fable unavailable or rate-limited |
| T2 | `claude-sonnet-5-5` | Lead-facing writing, NEPQ conversations, standard agent work |
| T3 | `claude-haiku-5-5` | High-volume classification, tagging, summaries, routing |

## Default assignments

| Agent | Default | Escalates to | Notes |
|---|---|---|---|
| Orchestrator | T1 | — | Few calls per day, every one matters |
| Census, full analysis and synthesis | T1 | — | Weekly full run plus daily incremental synthesis |
| Census, per-contact labeling | T3 | T2 | Escalate when confidence is low or labels are ambiguous |
| Sofia | T2 | T1 | |
| Outreach / prospecting | T2 | T1 | |
| Baton | T2 | T1 | TODO: confirm role |
| Marketing / ads | T2 | T1 | Fable for strategy, Sonnet for copy |
| Lead router / classifier | T3 | T2 | |
| Logging, summaries, data cleanup | T3 | — | |
| Contract drafting (later) | T1 | — | Always human-reviewed |
| Monitor | T2 | T1 for the weekly review | |
| Ledger | T3 | T2 for the written report | |
| Coach | T2 | T1 for experiment design | |

## Escalation is per call, not per agent

### T2 → T1
| Code | Trigger | EDIT: threshold |
|---|---|---|
| `HIGH_VALUE` | Seller with listing intent, or estimated price above threshold | `$400,000` |
| `HOT_REPLY` | Lead reply shows intent, a timeline, or an objection | — |
| `SENSITIVE` | Upset lead, complaint, opt-out dispute, legal question, fair-housing risk | always |
| `LOW_CONFIDENCE` | Self-rated confidence below threshold | `< 0.7` |
| `QA_FAIL` | Draft failed the compliance gate or QA twice | `2` |
| `MULTI_STEP_PLAN` | Task spans 3+ tools or agents | `3` |
| `MANUAL` | Flagged by a human | — |

### T3 → T2
| Code | Trigger | EDIT: threshold |
|---|---|---|
| `LOW_CONFIDENCE` | Classification confidence below threshold | `< 0.8` |
| `AMBIGUOUS` | Contact fits 2+ segments | — |
| `FREEFORM_NEEDED` | The output has to be a written message, not a label | — |

### Never escalate
Bulk tagging, logging, dedupe, simple summaries, and retries of a call that already failed once.

## Guardrails
| Guardrail | Behavior | EDIT |
|---|---|---|
| Fable daily cap per team | Fall back (Orchestrator → Opus, everyone else → Sonnet) and alert Chato | `$5/day` |
| Fable share cap | Ledger flags it when Fable is more than X% of a team's spend | `25%` |
| Per-agent daily cap | Pause non-urgent work and alert | per agent yaml |
| Runaway detector | More than N calls/min from one agent → pause and alert | `60/min` |
| Outage fallback | 3 Fable errors in a row → route T1 to Opus for 30 min | — |

## Other AI providers (Grok, Muse)

One repo and one server run every agent; the provider is a config choice per agent or per kind of task, not a
second codebase. `config/routing.yaml` lists providers (`xai`, `meta`; both use the OpenAI chat-completions format).

- Whole agent: `provider: meta` (and optionally `model:`) in `config/agents/<agent>.yaml`
- One kind of task: `task_routes: {trend_research: {provider: xai}}`
- Keys: `XAI_API_KEY`, `META_MODEL_API_KEY` in the Vault. Model ids and prices: verify in each console, then set
  `providers.<name>.default_model` and add the model under `pricing`.
- Every call still goes through `call_model()`: same budgets, same `agent_calls` log (the tier column shows the provider).
- Agents that see lead or CRM data stay on Claude unless the provider is added to `lead_data_providers`. That sends
  client data to another company, so it needs the broker's sign-off and a read of that provider's data terms.
- A missing key or model falls back to Claude and logs `PROVIDER_UNAVAILABLE`. Escalated calls always go to Claude.
