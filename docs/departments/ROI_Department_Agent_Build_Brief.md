# ROI Systems | Department Build Brief

## Paste this into Claude Code

Read this entire brief, inspect the repo, and implement Phase 1. Reuse the existing ROI Workforce architecture wherever possible. Build actual code, migrations and a runnable synthetic demo. Keep existing workflows working. Treat the remaining phases as the backlog. If there is no repository, scaffold TypeScript and PostgreSQL with a background worker and a minimal review dashboard. Keep live imports, outreach, CRM writes and booking disabled in the demo. Report files changed, commands run, observed test results, and any missing integration capabilities.

## Operating model

ROI Systems runs one platform. Each brokerage has an isolated workspace. Each department has an owner, a defined workflow, approved sources, and measurable handoffs. Each playbook within a department sets eligibility, timing, and what gets escalated. Reuse Atlas, Nova, Pipeline Hunter, Scout, Pulse, Echo, Closer, Guardian, Insight, and the Orchestrator across departments. Deploy shared workers by default. Dedicated deployments use the same code and workflow definitions.

| Department | Inputs and responsibilities | Output and human owner |
|---|---|---|
| Cold Prospecting | Approved seller opportunity feeds or CSVs. Verify listing status, match against CRM, classify into a playbook and prepare reviewed outreach. | Verified opportunity or inbound reply. Prospecting lead owns the queue. |
| Database Reactivation | Authorized FUB history, dated tasks, buyer/seller intent, and signs of renewed interest. Pipeline Hunter finds actionable gaps and Echo drafts relevant follow-up. | Dated next step or reopened conversation. Assigned agent owns follow-through. |
| Buyer Matching & Appointments | Verified criteria, licensed MLS access, supported Ruuster events, calendar availability. Scout matches, Echo drafts, Closer handles explicit appointment interest. | Reviewed shortlist or appointment proposal. Assigned agent verifies property access and takes over. |
| Transaction Support | Verified offers and under-contract records, coordinator handoffs, last substantive communication. | Dated next step or escalation under the team's 12–48-hour follow-up standard. Agent or coordinator owns resolution. |
| Brokerage Onboarding | Signed agreement, brokerage admin, approved CRM connection, roster, stages, ponds, policies. | First read-only pipeline report and broker launch decision. Sales rep sees setup status and blockers. |
| Team Accountability | Activity, calendar evidence, appointment outcomes, verified closings. | Pace Setter scorecards and coaching. Managers own lead-routing decisions. |

## Shared agent contracts

- **Orchestrator** accepts typed events, creates jobs, and prevents concurrent competing jobs on the same contact. Opt-outs and human takeover get priority.
- **Atlas** normalizes and deduplicates records, checks contact and property identity, and preserves provenance. Identity conflicts go to review.
- **Nova** extracts evidence-backed intent, criteria, and timing. Mark missing, stale and conflicting fields explicitly.
- **Pipeline Hunter** ranks eligible opportunities and recommends a next step. Relevance ranking cannot grant permission to contact.
- **Pulse** computes timing and applies cooldowns, quiet hours and frequency limits. It reschedules only when the reason is temporary.
- **Scout** matches verified criteria against approved inventory and rechecks current listing status before customer use.
- **Echo** produces channel-specific drafts. Use a verified detail, offer something useful and ask one low-pressure question. Never imply an existing relationship or use sensitive personal context in an opener.
- **Closer** proposes verified appointment slots on explicit interest. The agent verifies showing access and actual booking confirmation.
- **Guardian** is a deterministic permission check. It returns allow, hold, or deny with reason codes and an audit record.
- **Dispatcher** is the execution boundary. It independently rechecks authorization, policy and current state before performing the exact approved action. Record provider receipts and reconcile timeouts before retrying.
- **Insight / Pace Setter** report outcomes, data coverage and workflow performance. Track booked, held and closed as distinct events.

## Phase 1 — Cold Prospecting: expired-listing pilot

Implement approved CSV intake, validation, deduplication, evidence, scheduling, draft review, and a simulated dispatcher. Use fictional data only. Build a source adapter boundary for future PropStream or MLS access. Provider access, export rights, permitted uses and supported fields must be verified before enabling a live adapter. Avoid scraping as a fallback.

### Intake

Accept a CSV with columns source_record_id, external_listing_id, property_key, market, listing_status, status_at, observed_at, owner_name, phone and email. Use synthetic examples. Require a source and import ID supplied by the authorized workspace operator. Normalize timestamps to UTC while retaining their source timezone. Quarantine invalid timestamps, unknown mappings and identity conflicts. Show counts for read, imported, updated, duplicate, rejected and held rows.

Use tenant + source + source_record_id to dedupe imports, and tenant + canonical listing + status transition to avoid reprocessing repeated source observations. Check for existing CRM contacts and active human conversations before proposing cold outreach. Use verified provider IDs first. Keep ambiguous property and contact matches in review.

### Playbooks

| Playbook | Decision | Pilot scope |
|---|---|---|
| Expired | Confirm the listing expired, check for a relist or active representation, and review channel eligibility. A possible offer of value is a pricing or marketing review. | Implement the end-to-end synthetic workflow. |
| Withdrawn | A withdrawal can be temporary. Hold until status and representation can be verified. | Configuration stub. |
| Canceled | Confirm cancellation and verify any ongoing representation or relist before advancing. | Configuration stub. |
| Estate-related | Send to a designated human specialist for ownership, authority, timing and sensitivity review. Keep sensitive details out of drafts and model inputs where unnecessary. | Human review only. Keep automated outreach disabled. |

### Timing

Persist received_at, status_occurred_at, status_verified_at, review_due_at and eligible_after separately. Let the brokerage configure the review delay and timezone per playbook. A synthetic demo may use a 48-hour review delay. Treat that value as a test setting, never as permission to contact. Missing or stale evidence, suppression, unresolved representation, unsupported channel permission, recent human contact and unknown timezone can hold the row. Revalidate when the job becomes due and again immediately before any approved execution. Use the contact's timezone for contact windows, including daylight-saving transitions.

### Review and handoff

Display source evidence, listing status, assignment, consent status, timing and draft. A reviewer can approve the exact version, edit and resubmit, defer, reject or hand off. Editing content, destination or channel invalidates the previous approval. Incoming replies pause scheduled follow-ups. Route substantive replies to the assigned licensed agent with a short evidence-backed brief. Opt-out events suppress queued sends and update all relevant channel checks.

Example synthetic draft:

> Hi Jordan, this is Alex with Example Realty. I can put together a fresh look at what comparable homes sold for nearby. Would that be useful, or has selling moved off the table for now?

### Data and execution

Reuse tenant-scoped tables where available. Minimum records: source imports, source observations, contact/listing identities, opportunities, playbook versions, scheduled jobs, draft versions, policy decisions, approvals, execution outbox, receipts and outcomes. Enforce tenant scope in the database and service layer. Keep credentials in a secret store. Minimize personal data in logs and model prompts.

Suggested opportunity states: imported → verification → review → approved → due → dispatched → replied → handed_off. Support held, rejected, suppressed, failed and outcome_unknown. Make job creation and outbox insertion transactional where they share a state change. Use one stable idempotency key per intended action. A timeout with uncertain provider acceptance needs reconciliation before a retry.

### Dashboard and acceptance

Build an import summary, opportunity queue, evidence view, approval panel and activity audit. Filter by department, playbook, status, owner and due date. Show reason codes including duplicate_event, identity_conflict, status_unverified, active_representation, owner_in_conversation, opted_out, channel_permission_unknown and approval_stale.

Demonstrate that:

1. Reimporting the same CSV yields one effective opportunity and one intended action.
2. A verified synthetic expired record becomes reviewable only when due.
3. A relist, opt-out or human takeover after approval prevents dispatch.
4. Withdrawn, canceled and estate records take their configured review paths.
5. Editing a draft invalidates approval. Two workers cannot dispatch the same action.
6. One brokerage cannot view or act on another's records.
7. An uncertain provider response is reconciled before retrying.
8. No demo workflow contacts a person, writes to live FUB, or books a meeting.

## Rollout

- **Phase 1:** Prove the expired-listing review workflow at Lightbourn with synthetic fixtures, then validate authorized read-only data in shadow mode.
- **Phase 2:** Add approved FUB reactivation, seller playbooks and the brokerage onboarding checklist. A second brokerage must get its own read-only report through the same setup flow.
- **Phase 3:** Add approved Scout and Ruuster capabilities, appointment coordination, Transaction Support and Pace Setter outcome reporting. Confirm supported events and permissions before relying on them.
- **Phase 4:** Launch limited live channels after brokerage approval and verified operational checks. Add dedicated deployment only where required. Use the same release process across tenants.

Measure verified opportunities, reviewed drafts, positive replies, held qualified appointments, handoff time, confirmed closings, opt-outs, duplicate prevention and cost per held appointment. Report counts with their denominators and distinguish unknown outcomes from zero. The first milestone is one complete trace from imported event to reviewed follow-up and documented handoff.
