# 05: Compliance & Onboarding

> Not legal advice. Have a Texas attorney review the onboarding agreement and this doc before the Lightbourn pilot. ROI sends at volume on behalf of multiple teams, so the stakes are real.

## What the onboarding disclosure DOES do
A signed onboarding agreement in which the team and each agent:
- acknowledge how ROI works (AI drafts and sends messages in their name, from their CRM number)
- authorize ROI to act on their CRM account as an admin team member
- confirm they will only load leads who gave consent to be contacted
- accept the listed risks (number flagging, CRM account action, lead complaints)
- agree to the guardrails ROI enforces, which they cannot turn off

This protects ROI in its relationship with the team and sets expectations.

## What it CANNOT override
1. **Lead consent.** TCPA and Texas law run between the sender and the **lead**. A team's waiver doesn't create consent from their leads.
2. **The CRM's terms.** The CRM can still act on its own account (e.g. lock a login used by a bot) no matter what the team signs with ROI.
3. **Carriers.** Numbers get filtered on volume and spam patterns no matter what any contract says.

## Texas SB 140 (effective Sept 1, 2025)
VERIFY all of this with counsel:
- Text messages now count as "telephone solicitation" under Texas law, with a private right of action (through the DTPA) and AG enforcement of up to $5,000 per violation.
- The law lists an exemption for **licensed real estate professionals acting within the scope of their license**. Open question for counsel: does it cover ROI as the vendor sending on the agent's behalf?
- Per the Texas SOS, consent-based texts don't require the telephone solicitation registration.

## Guardrails ROI enforces (non-negotiable, not editable by Coach)
| Rule | Implementation |
|---|---|
| Consent on file | `consent` table: source, date, scope. No record → no marketing text. |
| Opt-out | STOP/UNSUBSCRIBE/"don't text me" and similar → immediate suppression across all agents and teams on that number. One confirmation text max. |
| Quiet hours | Send only inside `contact_hours.proactive_outreach` (the team set 8 AM to 8 PM; this spec's first draft said 9 AM). VERIFY the federal and Texas windows with counsel. |
| Frequency cap | Max EDIT 2 unanswered texts per lead per 7 days |
| Identification | First message identifies the agent and brokerage |
| AI honesty | If a lead sincerely asks whether they're talking to a bot or AI, never deny it. Answer honestly and offer the human agent. |
| Fair housing | No steering, no comments on neighborhood demographics, no "good schools/safe area" proxies, no targeting or excluding by protected class |
| Escalate, don't argue | Complaints, legal threats, and distress → stop automation on that lead and notify the agent |

## Onboarding checklist
- [ ] Onboarding agreement signed by the team lead/broker and each agent
- [ ] ROI added to the CRM as an admin team member
- [ ] CRM route chosen and tested (04)
- [ ] Consent sources mapped (which lead sources include text consent)
- [ ] Leads without documented consent are excluded from automated texting (call/email only, or manual)
- [ ] A2P 10DLC registration, if route 3 is used
- [ ] Quiet hours and caps configured for the team's time zone
- [ ] Agent signatures and voice captured (name, brokerage line)
- [ ] Escalation contacts set (who gets notified about hot and sensitive leads)
- [ ] Dry run: 20 drafts reviewed by the team lead before going live
