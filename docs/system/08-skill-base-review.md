# 08: Skill Base Review (what needs your decision)

The ROI Skill Base (35 playbooks) and the Hospitality / NEPQ brain draft were merged on 2026-12-04 at Isaiah Aranda's instruction. Where a draft disagreed with an approved rule, the existing rule stayed in effect and the draft's version is listed here. Nothing below is live: the team is in shadow mode.

## Conflicts. The existing rule is in effect until you decide.

| # | Draft says | Existing rule (file) | Recommendation |
|---|---|---|---|
| 1 | Coaching baseline "three daily conversations or four weekly appointments" (items 22, pipeline coach) | `team_standards.daily_conversations_min: 5` (tenants/lightbourn-group/policy.yaml) | Pick one. Change it through Roy, not in a skill. |
| 2 | Outreach "warm leads up to three useful touches across 10 days and cold leads up to two across 14 days" (item 8) | `sofia.new_lead_cadence_days: [0, 1, 4, 7, 10, 14, 21, 30]` and `frequency_caps` (config/policy.defaults.yaml) | The draft is gentler. Adopt it for cold lists if you want fewer touches; needs broker sign-off either way. |
| 3 | Opt-outs: "suppress the applicable channels and follow the scope of their request" (item 5); "Pause outreach when the person asks to stop" (brain draft) | "Honor every opt-out immediately" (config/brain/nepq-lead-brain.md); global suppression table (compliance gate) | Keep global and permanent. It is the safer reading. |
| 4 | "If the record lacks context, use a plain check-in" (item 5) | `pulse.value_first_required: true`; "Just checking in" is on the Never list (conversation_brain.md) | Keep. No reason, no touch. |
| 5 | Commission: "answer directly using the approved fee and scope" (item 1) | "No legal, financing or contract advice in generated client text. Route to Baton." (CLAUDE.md) | Supply approved fee wording; until then the agent answers. |
| 6 | Voice: "Isaiah-style", "Write in the assigned agent's approved voice" | "Sofia writes in The Lightbourn Group brand voice" (conversation_brain.md) | Sofia stays Sofia. Agent-voice drafts are for texts a human sends. |
| 7 | Monitor "check drafts for directness, tone, eligibility" and "halt external actions when core gates fail" (item 32, pilot priority) | The compliance gate checks every draft; the kill switch is a person's; auto-rollback per `oversight` (config) | Keep. Monitor samples and recommends. |
| 8 | "Agent has conversations but few appointments: Monitor verifies the denominator, Coach proposes one improvement, Compass rehearses" | Insight owns agent metrics; Coach experiments on prompts and never on people (docs/system/06-oversight-team.md) | Insight verifies and names the gap, Compass rehearses. Coach only if the fix is a prompt change. |
| 9 | Spend: "Only execute automatic holds if an approved rule ... authorize them" (item 30) | "spend changes need a human approval. Enforced in Guardian" (CLAUDE.md) | Keep propose-only. Revisit when ads are live. |
| 10 | Showing: Sofia checks availability and offers times (shared rule 3) | One holding message on a HOT handoff (`baton.client_holding_message`) | Reconciled, not blocked: the verified times go in that one message, and Baton fires at the same moment. Confirm you want this. |
| 11 | Escrow updates twice a week; post-close check-ins at 1 week and 30 days | No existing number / `pulse...past_client: 90` | Recorded under `pilot_proposals`; approve to activate. |

## Missing inputs (skills are draft-only on these until supplied)

- Authentic sent text samples for `brand-voice`.
- Approved fee and representation wording.
- Broker policy for social posts and ads (Critic), and named reviewers for contracts (Quill) and budgets (Spend).
- Monthly ad budget, cost-per-lead ceiling, and which paid ad accounts are active (Apex, Beacon, Signal, Tempo).
- Source-specific response windows for hot leads; today one rotation timeline applies to every source.
- Approved outreach permissions by source and channel for expired, withdrawn and FSBO owners. A do-not-call check is not built.
- Approved prospecting data sources for Ranger beyond the MLS feed.

## Draft-only agents (built 2026-12-05)

Prism, Radar, Lens, Loop, Commons, Studio, Critic, Ranger, Dialer, Anchor, Quill, Compass, Apex, Forge, Beacon, Signal, Tempo and Spend now have code in `workforce/src/roi/agents/`. Each files work items for a named person (`roi desk list`) and has no Guardian capability, so none can text, email, post, launch, pause or write to the CRM.

Not built, on purpose, until you approve it:

- Publishing a post, launching or pausing an ad, sending a contract or a client update. These are outside effects and need a Courier provider plus Guardian rules for each.
- Scheduled runs. These agents run when called (`roi desk`, or from code); they are not on the daily timer yet.
- Reading live social inboxes and ad accounts. Messages and spend figures are passed in; no platform connection exists.
- The full nine failure fixtures per agent. `tests/test_draft_agents.py` covers the golden path and the missing, stale, duplicate, opted-out, human-takeover, cross-tenant and prompt-injection cases where they apply, on SQLite and Postgres.

## Acceptance checks

| Scenario | Skills that run | Who owns the next step |
|---|---|---|
| Zillow buyer asks for a Saturday tour, in town one day | buyer-qualifying answers availability first; Booker verifies windows; Sofia's one message offers them; Baton's handoff note carries timing and priorities | The assigned agent (call inside the first-call window; owns notice, agreement and access) |
| Expired seller asks to revisit in February | expired-withdrawn-listings confirms eligibility and representation; the date is saved and beats the cadence; other queued touches are removed | Pulse holds the date; the owning agent is told |
| Agent has conversations but few appointments | Insight pipeline review verifies the count and names one gap; sales-coaching-rubric scores samples; Compass rehearses the appointment ask | The agent practices; the team lead reviews |
| Client wants a contract term explained in Spanish | bilingual-texting confirms the language; Quill routes the exact version and question to the licensed reviewer; escrow-client-updates tells the client when to expect the answer | The licensed reviewer |
| Housing ad crosses the approved budget ceiling | Spend flags it and proposes a pause; Guardian requires approval; Critic still owns creative and targeting review | The named budget owner |
| A signed amendment changes a deadline | Anchor marks the old reminder superseded, recalculates, and verifies the new date and owner before any notice | The licensed agent or coordinator |

## Reference pages for the human review

- Texas Real Estate Commission forms: https://www.trec.texas.gov/node/33
- TREC listing agreement FAQ: https://www.trec.texas.gov/does-trec-have-promulgated-listing-agreement-form
- HUD digital advertising guidance: https://archives.hud.gov/news/2024/FHEO_Guidance_on_Advertising_through_Digital_Platforms.pdf
- FTC Telemarketing Sales Rule guidance: https://www.ftc.gov/business-guidance/resources/complying-telemarketing-sales-rule
