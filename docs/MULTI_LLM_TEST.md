# Claude-only vs multi-LLM: how to run the test

Two copies of the same code. The only difference is config.

| Copy | Where | What runs the work |
|---|---|---|
| Claude only | `thenovaassist/roi-plus`, branch `merge/phase-1-consolidate` | Every agent on Claude (Fable, Opus, Sonnet, Haiku by tier) |
| Everything | branch `multi-llm` (or the second repo made from it) | Social planning and captions on Meta's Muse, trend research and ad angles on xAI's Grok, the rest on Claude |

## What differs on the multi-LLM copy

- `config/routing.yaml` -> `task_routes`: `trend_research`, `ad_angles` -> xai; `social_caption`, `content_plan` -> meta
- `config/agents/prism.yaml` -> `provider: meta`

Nothing else. Sofia, Outreach, Baton, Census, Nova, Scout, Roy, the compliance gate and the oversight agents stay on
Claude in both copies because they see lead or CRM data (`lead_data_agents` in `config/routing.yaml`).

## Before the other providers actually run

1. Put the keys in the Vault (or `.env`): `XAI_API_KEY`, `META_MODEL_API_KEY`.
2. Set `providers.xai.default_model` and `providers.meta.default_model` in `config/routing.yaml` to the model ids
   shown in each provider's console, and add their prices under `pricing`.
3. `roi doctor`.

Until both are done, those calls fall back to Claude and an audit row `PROVIDER_UNAVAILABLE` is written, so nothing breaks.

## Running a fair test

- Same team, same day plan, both in shadow mode. Use two Supabase projects (or two team slugs) so the numbers don't mix.
- Give each copy the same week.
- Compare with `roi ledger --weekly` on each: cost by agent and by model, calls, failures, review holds.
- Quality: have one person score 20 pieces of social output from each copy blind (on voice, usable without edits, fair-housing clean).
- Keep Critic (fair-housing review) on Claude in both, so the judge is the same.
