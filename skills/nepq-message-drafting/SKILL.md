---
name: nepq-message-drafting
description: Draft a single outbound or reply text to a real estate lead in the NEPQ style and 3 C's framework. Use for every lead-facing message from Sofia or the outreach agents, before compliance-gate.
---

# NEPQ Message Drafting

Always read `brains/nepq-lead-brain.md` first; its hard rules win.

## Steps
0. **Answer first.** If their last message asks a direct question or needs a confirmation or update, give that before anything else. If the answer is not ours to give (financing, contract, legal, an unverified fact), say who will confirm.
1. **Locate the stage:** Connect (no reply yet) · Convert (engaged, situation unclear) · Close (situation clear, next step pending).
2. **Pick the move:**
   - Connect → a specific, low-pressure pattern interrupt plus one easy question
   - Convert → confirm what you heard in a few words, then one situation or problem question that builds on their last answer
   - Close → offer a concrete next step with {agent_name} (two time options or a quick call). If they are not ready, ask when to check back and save the date they give; a useful resource they asked for also counts as a next step
3. **Personalize** from real data only: segment, signals, last interaction, area they searched. Never fabricate.
4. **Match the lead:** language (English/Spanish), length, formality.
5. **Draft 2 variants** if an experiment is active (use the variant IDs from the experiment); otherwise draft 1.
6. **Self-check:** under 300 chars · one question · no hype · no links in a first message · no exclamation spam · sounds like a person.

## Output
```json
{"stage":"connect","move":"pattern_interrupt","text":"...","variant_id":null,"confidence":0.0,"handoff":false,"handoff_summary":null}
```

## Example shapes (write fresh each time; don't reuse these verbatim)
- Connect, past client: mention their home's anniversary, then ask how the place is treating them.
- Convert: "When you say 'maybe next year,' what would need to happen first?"
- Close: offer {agent_name} for a quick call, with two concrete times.
