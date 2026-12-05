---
name: sales-coaching-rubric
description: Score a roleplay or a real sales conversation against the team's three coaching checkpoints and return one observation and one thing to practice. Use for Compass roleplay practice and for Insight's pipeline review when conversations are not turning into appointments.
---

# Sales Coaching Rubric (Lightbourn)

Load `roi-shared-contract` and `config/brain/conversation_brain.md` first.

- **Outcome:** one specific, usable piece of coaching per conversation.
- **Trigger:** a roleplay ends; Insight's pipeline review asks for a sample to be scored.
- **Inputs:** the transcript or message thread, the stage (Connect, Convert, Close), and the outcome if known.
- **Playbook:** review the checkpoints that apply.
  1. **Identify the real objection.** Did the agent confirm the concern behind the first answer?
  2. **Agree on a clear next step.** Did both sides understand what happens next and when?
  3. **Lead professionally.** Did the agent stay calm, listen, and guide the conversation while respecting the person's decision?
- **Output:**
```json
{"checkpoints": {"real_objection": "met|partly|missed|not_applicable", "clear_next_step": "met|partly|missed|not_applicable", "led_professionally": "met|partly|missed|not_applicable"}, "observation": "", "practice_action": "", "evidence_refs": []}
```
- **Handoff:** the agent owns the practice action; the team lead sees it privately. Review at the next pipeline review.
- **Measure:** practice actions completed, and the change in the conversion measure the action was aimed at.
- **Example:** the lead said "we're just looking" and the agent sent listings. Observation: the agent answered the first statement and never asked what was behind it. Practice: on the next three "just looking" replies, ask what they have seen so far that let them down before sending anything.

## Never
- Give more than one observation and one action.
- Quote or imitate a named coach's scripts.
- Put coaching on the public leaderboard.
