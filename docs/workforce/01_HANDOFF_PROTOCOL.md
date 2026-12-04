# ROI Handoff Protocol

Version 2.0. Every agent-to-agent and agent-to-human handoff, what triggers it, what travels with it, and the deadline. Numbers come from `config/policy.defaults.yaml` (key shown in brackets).

## Rules that apply to every handoff

1. **One owner at a time.** Every contact has exactly one active workflow owner in Maestro's state. A handoff ends when the receiver acknowledges it, not when the sender sends it.
2. **Acknowledge or bounce.** The receiving agent returns `accepted`, `needs_review`, `blocked` or `insufficient_data` within its deadline. Silence past the deadline is a failed handoff; Maestro retries once, then routes to the human review queue.
3. **Payload travels whole.** The handoff carries `trace_id`, `contact_id`, the reason code, evidence refs, and the open questions. The receiver never has to re-ask a client something already known.
4. **Humans beat automation.** Any human call, text or email on a contact pauses Sofia and Pulse for 72 hours [baton.human_takeover_pause_hours]. Opt-outs stop everything within 60 seconds [consent.suppression_propagation_seconds].
5. **Every outside effect** goes proposal -> Guardian -> (human approval if required) -> outbox -> Courier -> receipt -> audit.
6. **Every handoff is logged** for Insight with timestamps for sent, accepted and completed.

## Handoff catalog

| ID | From | To | Trigger | Payload | Deadline |
|---|---|---|---|---|---|
| H-01 | FUB / lead source | Atlas | New person, note, text, call, email, stage change (webhook) | Provider event, provider IDs | Ingest within 60 s [atlas.webhook_ingest_seconds]; poll fallback every 5 min |
| H-02 | Atlas | Nova | New or changed contact snapshot with new evidence | Canonical snapshot, evidence bundle, coverage flags | Nova result within 2 min |
| H-03 | Nova | Baton | Temperature = HOT [temperature.hot_if_any] | Opportunity profile, why HOT, open questions, protected-owner flag, language | Baton fires within 60 s |
| H-04 | Nova | Sofia | HOT (one holding message only) or WARM | Profile, conversation context, next best question | Draft within 3 min [sofia.draft_within_minutes_of_eligible_event] |
| H-05 | Nova | Pulse | Temperature = NURTURE | Timeline, preferences, last touch | Next-check date set within 10 min |
| H-06 | Nova | Scout | Criteria complete enough (max price + area + beds) or criteria changed | Criteria package with freshness | Matches within 30 min |
| H-07 | Nova | Human review | Contradicting facts | Both facts, sources, timestamps | Reviewed within 24 h [contradiction_review_hours] |
| H-08 | Scout | Sofia | Match package ready | Up to 5 matches, fit reasons, mismatch warnings, snapshot time | Status recheck within 60 min of send |
| H-09 | Sofia | Nova | Any client reply | Raw reply, extracted objection, criteria feedback | Nova update within 2 min |
| H-10 | Sofia | Booker | Appointment intent (agrees to meet, asks when, asks to see a home) | Intent type (buyer consult, seller consult, showing), constraints | 2 verified slots within 5 min |
| H-11 | Sofia | Baton | Handoff threshold (see list below) | Reason code, transcript excerpt, what was promised | Baton fires within 60 s |
| H-12 | Pulse | Sofia | Check-in due with a value-first reason | Reason, evidence, cadence position | Draft within 3 min; sent only inside contact hours |
| H-13 | Booker | Guardian -> Courier | Slot accepted by client | Hold, calendar IDs, confirmation text | Hold 15 min [booker.hold_minutes] |
| H-14 | Booker | Baton + Insight | Appointment confirmed | Confirmed package, client brief, access details (showings) | Agent brief delivered within 5 min |
| H-15 | Baton | Licensed agent | HOT or threshold handoff | Handoff brief (see template) | Rotation timeline below |
| H-16 | Licensed agent | Baton | Accept (claim in FUB, reply 1, press 1) | Agent ID | First call attempt logged within 5 min of accept |
| H-17 | Licensed agent | Maestro | Release to ROI, or 14 days no human activity on a non-appointment lead | Disposition, notes | Owner veto window 24 h, then Pulse |
| H-18 | Platform desk | Atlas | Lead DM captures phone or email with a permitted basis | Platform, thread link, captured fields, campaign source | Within 5 min of capture |
| H-19 | Platform desk | Radar | Every inbound DM and comment | Category, lead intent, responder, timestamps | Triage within 5 min [social.dm_triage_within_minutes] |
| H-20 | Radar | Inbox owner (human) | Lead-intent DM unanswered 15 min (08:00-21:00) | Thread link, category, summary | Escalate to Isaiah and Isacc at 30 min |
| H-21 | Prism | Platform desks | Weekly content plan approved | Briefs per platform, claims with sources | Plan due Sunday 18:00 |
| H-22 | Any proposer | Guardian | Proposed outside effect | Exact payload and hash | Decision within 500 ms p95 |
| H-23 | Guardian | Human review queue | REVIEW decision | Reason codes, remediation | Reviewed within 4 business hours |
| H-24 | Guardian | Maestro + Insight | DENY | Reason codes | Immediate |
| H-25 | Courier | Atlas + Insight + Maestro | Provider receipt or failure | Receipt, provider ID, outcome | Unknown outcomes reconciled within 15 min |
| H-26 | Insight | Maestro + humans | Daily, weekly reports and recommendations | Metrics with coverage notes | 07:00 daily, Monday 08:00 weekly |
| H-27 | Anyone | Guardian | Opt-out keyword or request | Contact, channel, message | Suppression live within 60 s; Maestro cancels every queued item |

## Sofia -> Baton threshold list (H-11)

Hand off immediately when the contact:
- asks for a call, consultation, showing, valuation, offer discussion or listing appointment
- asks a financing, contract, inspection, legal or tax question
- shows high urgency (needs to move within 30 days, has a deadline)
- becomes emotional, upset, or mentions a sensitive life event
- complains about the team, an agent, or the messages
- says they already have an agent (record it, stop outreach, alert owner)
- sends anything Sofia can't classify after one clarifying question

## Baton rotation (H-15) - the "first to claim" path with names attached

Times are minutes after Baton fires. If there is no protected owner, every step starts 3 minutes earlier.

| Minute | Step |
|---|---|
| 0 | Baton writes the "ROI HANDOFF BRIEF" note on the FUB contact, tags `roi-hot`, creates a FUB task. Sofia sends one holding message to the client if consent and contact hours allow. |
| 0-3 | **Protected owner** (assigned agent active in the last 30 days, or existing client relationship) gets an exclusive alert: FUB task + text + voice call "press 1 to accept". |
| 3-9 | **Sequential rotation:** next 3 lead-on agents, 2 minutes each. Order is fair share: the agent with the fewest HOT offers in the last 7 days goes first. Spanish-speaking agents go first for Spanish contacts. |
| 9-12 | **First-to-claim broadcast** to every lead-on agent. First accept wins. |
| 12 | **Escalate** to Isaiah and Isacc (text + call). Team lead assigns or takes it. |
| 15 | No owner = **incident** logged for Insight (client care SLA missed). |
| 30 | **Critical page** to escalation contacts. |

After acceptance:
- First call attempt must be logged in FUB within 5 minutes. No attempt at 10 minutes reopens the rotation (claim revoked, owner notified, nothing silent).
- The existing claim-accountability rule still applies: no booked appointment by the first 8:00 a.m. at least 12 hours after the claim sends the lead back to its pond.
- Outside 08:00-21:00 the rotation queues to start at 08:00. HOT leads never wait silently overnight: Sofia's holding message (if allowed) tells the client when to expect a call.
- A protected relationship is never reassigned silently. Reassignment requires a recorded reason and a notification to the prior owner.

## Handoff brief template (what the agent sees)

```
ROI HANDOFF BRIEF  |  HOT  |  trace 7f3a...
Who: Maria G.  |  Prefers: text, Spanish  |  Source: Instagram DM (Lens), reel "79928 new builds"
Why now: Asked to see a home this weekend. Timeline: 60 days (stated Dec 1).
Known: First-time buyer. Max $310K. 3 bed. Far east / Horizon. Renting, lease ends Feb.
Unknown: Pre-approval status (not verified). Who else is involved in the decision.
Last messages: [3 most recent, with timestamps]
Promised: Sofia told her an agent would call before 6:00 p.m.
Do next: Call within 5 minutes. Ask about lender status. Offer buyer consult with Isacc.
```

## Disposition (required within 24 h of first conversation)

`appointment_set`, `nurture_short_lt_90d`, `nurture_long`, `not_interested`, `wrong_number`, `already_has_agent`, `do_not_contact`, `unreachable_after_attempts`, `duplicate`, `recruit_not_client`. Reminders at 24 and 36 hours, team lead escalation at 48 hours. Baton never closes a handoff without one.

## Stage touch limits (nobody goes quiet)

| Stage | Max days without a touch |
|---|---|
| New lead, first 7 days | 2 |
| HOT / active | 3 |
| WARM | 7 |
| Appointment set | 2 |
| Nurture | Pulse cadence |
| Past client | 90 |

Maestro checks these limits every morning at 06:45 and routes each breach to the right agent (Sofia draft, Pulse check-in, or Baton reminder to the owner).
