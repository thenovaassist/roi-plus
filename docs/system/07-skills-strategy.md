# 07: Skills Strategy

## Short answer
Yes. Invest in skills, but as one layer of five, not the whole system.

| Layer | Put here | Don't put here |
|---|---|---|
| **MCP tools** | Anything that *does* something: send, search the CRM, write a tag, log | Judgment or how-to |
| **Skills** | Repeatable *procedures* and know-how: how to analyze a CRM, how to draft an NEPQ text, how to pick a send route | Identity, or facts that change daily |
| **Agent prompts** | Who the agent is, its job, its limits, which skills and tools it uses | Long procedures (move those into skills) |
| **Brains** | Doctrine shared across agents (NEPQ, 3 C's, compliance stance) | Agent-specific details |
| **Config** | Numbers: thresholds, caps, prices, models | Logic |

## Why skills are worth it for ROI
1. **Cheaper context.** A skill loads only when needed, so agents don't carry every playbook in every call.
2. **Reuse.** Sofia and the outreach agents share `nepq-message-drafting`. Fix it once and everyone improves.
3. **The perfect unit for Coach.** Skills are small, versioned, and testable. Coach experiments on a skill version, not on a whole agent.
4. **Product.** Skills are portable. They can be packaged for ROI+ education clients, or as tiers (basic vs. pro skill packs).
5. **White-label.** Team-specific details (voice, signature, market) live in config and get injected into skills; the skill itself stays generic.

## Rules of thumb
- If two agents need the same procedure → make it a skill.
- If a prompt section passes ~40 lines of how-to → move it into a skill.
- If it touches the outside world → it's an MCP tool, and a skill can *call* it.
- Every skill has: when to use it, its steps, its output format, and its hard rules.

## Skill base (December 2026)

The 35-item ROI Skill Base is merged: 33 new skills, plus amendments to roi-scout (listing match), roi-pulse (sphere and past clients), roi-baton (handoff note) and roi-insight (morning report). Shared rules live in `config/brain/conversation_brain.md`. Open conflicts and missing inputs: `docs/system/08-skill-base-review.md`.

## Skills roadmap
| Now (pilot) | Next | Later |
|---|---|---|
| crm-census-analysis | listing-alert-drafting | trec-contract-drafting |
| nepq-message-drafting | objection-handling | voice-call-playbook (Roy) |
| compliance-gate | appointment-setting | ads-campaign-builder |
| crm-send-router | past-client-nurture | market-update-writer |
| ops-report | lead-reactivation | team-onboarding |
