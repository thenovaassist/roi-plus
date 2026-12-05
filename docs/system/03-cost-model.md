# 03: Cost Model

VERIFY: prices against https://platform.claude.com/docs/en/about-claude/pricing before launch. Figures below are as of Dec 2026.

## API prices (per million tokens)

| Model | Input | Output | Cache read |
|---|---|---|---|
| Fable 5.2 | $8.00 | $40.00 | $0.20 |
| Opus 5.5 | $4.00 | $20.00 | $0.20 |
| Sonnet 5.5 | $2.00 | $10.00 | $0.10 |
| Haiku 5.5 (prompts ≤100K tokens) | $0.10 | $0.50 | $0.01 |

Notes: thinking tokens bill as output. Haiku 5.5's rate jumps 5× above 100K-token prompts, so keep Haiku prompts small. The Batch API is roughly half price; use it for Census and other overnight work that isn't time-sensitive.

## Per-action estimates

Assumptions: the system prompt plus brain (~5K tokens) is **cached**, lead context is ~2K tokens uncached, output is ~800 tokens including thinking.

| Action | Model | Est. cost |
|---|---|---|
| Draft one outreach text | Sonnet | **~$0.0125** |
| Draft one escalated text | Fable | **~$0.049** |
| Classify / label one contact | Haiku | **~$0.0002** |
| Census labeling, 10,000 contacts | Haiku | **~$2** (about half that on Batch) |
| Census weekly synthesis (~200K in / 10K out) | Fable | **~$2** |
| Ledger daily rollup | Haiku | < $0.01 |

**Rule of thumb:** $10/day on Sonnet ≈ 500–800 AI-drafted texts. Split across a 10-agent team, that's 50–80 per agent per day.

SMS carrier/Twilio fees are separate. They're $0 extra when the CRM sends natively on the team's own plan (see 04).

## Prompt caching is mandatory
Put the brain, the agent prompt, and the skills at the top of the prompt and mark them cacheable. Without caching, the Sonnet per-text cost roughly doubles.

## Budget philosophy: caps don't stop growth
- AI cost is rarely the real limit. **Deliverability and compliance are** (see 04/05). The daily **send cap** protects the number's reputation. The **AI budget** protects margin.
- "Pickier" comes from **Census ranking**: agents work the Outreach List top-down until they hit the cap.
- **80/20 explore/exploit:** 80% of daily sends go to segments and messages that are proven to work. 20% are reserved for Coach's experiments (new segments, angles, send times). That's how the system keeps learning under a fixed budget.
- Budgets are reviewed weekly. If cost per appointment is falling, Ledger can recommend raising the budget.

## Unit economics Ledger tracks
cost per message · cost per reply · **cost per appointment** (the north star) · cost per lead analyzed · Fable share · cost per team vs. what the team pays
