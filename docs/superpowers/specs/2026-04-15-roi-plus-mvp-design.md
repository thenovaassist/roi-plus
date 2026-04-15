# ROI+ MVP Design Spec

**Date:** 2026-04-15
**Status:** Approved
**Author:** Brainstorming session — Claude + Chato

---

## 1. Overview

ROI+ is an all-in-one operating system for real estate agents. It consolidates prospecting, deal management, AI-powered automation, sales training, listing marketing, and analytics into a single app with a Jarvis AI assistant orchestrating everything.

**MVP scope (Month 1):** Command Center + Deal Management + Jarvis AI Layer + Integrations Hub. Prospecting, Role-Play Lab, Listing Studio, and Analytics are deferred to months 2-6.

**Starting point:** Fresh build from scratch per the game plan. The existing Isaiah prospecting agent (Python) is reference material only — its logic will be ported into the Auto-Prospecting Bot feature when we build the Elite tier (Month 4-6).

**Testing strategy:** Reuse existing ROI Prospect API credentials (Supabase, Claude API, Follow Up Boss, ElevenLabs) for development and testing.

---

## 2. Tech Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js (App Router) + TypeScript, deployed on Vercel |
| UI Components | shadcn/ui primitives, fully customized |
| Styling | Tailwind CSS with CSS variables for theme tokens |
| Backend | Supabase (PostgreSQL + Auth + Realtime + Edge Functions + Vault) |
| AI / LLM | Claude API via Anthropic SDK — structured outputs with Zod schemas |
| Voice (deferred) | ElevenLabs for Jarvis voice interface (Month 5+) |
| Billing | Stripe for subscription management |
| Email | Google Gmail API + Microsoft Graph API via OAuth 2.0 |
| Calendar | Google Calendar API + Microsoft Graph API via OAuth 2.0 |
| CRM Sync | Follow Up Boss REST API (first adapter), extensible to KVCore, LionDesk, etc. |
| Automation | Supabase Edge Functions for scheduled tasks, webhook processing, workflow execution |

---

## 3. Architecture

**Approach:** Monolith-first. Single Next.js app, single Supabase project, one Vercel deployment. Modules are feature folders, not separate apps. Refactor boundaries later when we know the real pain points.

### Project Structure

```
roi-plus/
├── app/                          # Next.js App Router
│   ├── (auth)/                   # Auth pages (login, signup, onboarding)
│   │   ├── login/page.tsx
│   │   ├── signup/page.tsx
│   │   └── onboarding/page.tsx
│   ├── (dashboard)/              # Authenticated layout wrapper
│   │   ├── layout.tsx            # Sidebar nav + Jarvis sidebar + top bar
│   │   ├── page.tsx              # Command Center (home)
│   │   ├── deals/
│   │   │   ├── page.tsx          # Deal list view
│   │   │   └── [id]/page.tsx     # Deal detail view
│   │   ├── settings/
│   │   │   ├── page.tsx          # General settings
│   │   │   └── integrations/page.tsx  # Integrations hub (Nucleus)
│   │   ├── prospects/            # Stub — Month 2+
│   │   ├── training/             # Stub — Month 3+
│   │   ├── listings/             # Stub — Month 3+
│   │   └── analytics/            # Stub — Month 4+
│   ├── portal/
│   │   └── [slug]/page.tsx       # Public client portal (no auth)
│   └── api/                      # API routes
│       ├── jarvis/               # Claude API calls, workflow execution
│       ├── deals/                # Deal CRUD, contract parsing
│       ├── integrations/         # OAuth callbacks, webhook handlers
│       └── sync/                 # CRM sync endpoints
├── components/
│   ├── ui/                       # Design system primitives (shadcn/ui)
│   └── modules/
│       ├── command-center/       # Command Center components
│       ├── deals/                # Deal module components
│       ├── jarvis/               # Jarvis sidebar, briefing bar, workflow UI
│       └── settings/             # Settings & integrations components
├── lib/
│   ├── supabase/                 # Client, server client, types, migrations
│   ├── jarvis/
│   │   ├── prompts/              # Versioned system prompts
│   │   ├── workflows/            # Workflow engine (intent parser, query builder, executor)
│   │   ├── insights.ts           # Proactive insight generator
│   │   └── context-builder.ts    # Assembles context per request type
│   ├── crm/
│   │   ├── interface.ts          # CRMAdapter interface
│   │   ├── adapters/
│   │   │   ├── fub.ts            # Follow Up Boss adapter
│   │   │   └── native.ts         # ROI+ native contact store
│   │   └── sync.ts               # Sync orchestrator
│   ├── email/
│   │   ├── gmail.ts              # Gmail API client
│   │   ├── outlook.ts            # Microsoft Graph client
│   │   └── threading.ts          # Email-to-contact/deal matching
│   ├── calendar/
│   │   ├── google.ts             # Google Calendar API
│   │   ├── outlook.ts            # Outlook Calendar API
│   │   └── ics.ts                # .ics file generation for universal calendar sync
│   ├── messaging/
│   │   └── dispatch.ts           # SMS/email dispatch abstraction
│   └── utils/
├── hooks/                        # Shared React hooks
├── types/                        # Global TypeScript types
├── supabase/
│   ├── migrations/               # SQL migration files
│   └── functions/                # Edge Functions (cron jobs, webhooks)
└── public/                       # Static assets, logo
```

---

## 4. Design System

**Quality bar:** Stripe Dashboard / Vercel level. No generic template aesthetics.

**Principles:**
- Typography does the heavy lifting — hierarchy through font weight and size, not colored boxes or heavy borders
- Monochrome-first — 95% grayscale, orange (#FF6B00) only where it carries meaning (CTAs, active states, brand mark, status indicators)
- Generous whitespace — things breathe, no cramming
- Light mode default, dark mode as a toggle — both built into the design system from day one

**Brand color:** Orange #FF6B00 (from the ROI+ logo — white house/ROI text on orange background)

**Light mode palette:**
| Token | Value | Usage |
|---|---|---|
| `--background` | #f5f5f7 | Page background |
| `--card` | #ffffff | Card/panel surfaces |
| `--border` | #e5e5e7 | Borders, dividers |
| `--foreground` | #1a1a1a | Primary text |
| `--muted` | #999999 | Secondary text, labels |
| `--accent` | #FF6B00 | Brand, CTAs, active states |
| `--accent-hover` | #E55F00 | Hover state for accent |
| `--success` | #22c55e | Positive indicators |
| `--warning` | #f59e0b | Warning indicators |
| `--destructive` | #ef4444 | Error, critical, overdue |

**Dark mode palette:**
| Token | Value | Usage |
|---|---|---|
| `--background` | #1a1a1e | Page background |
| `--card` | #222226 | Card/panel surfaces |
| `--border` | #2e2e33 | Borders, dividers |
| `--foreground` | #f0f0f0 | Primary text |
| `--muted` | #777777 | Secondary text, labels |
| `--accent` | #FF6B00 | Brand (same in both modes) |
| `--accent-hover` | #FF8C33 | Hover state for accent |
| `--success` | #4ade80 | Positive indicators |
| `--warning` | #fbbf24 | Warning indicators |
| `--destructive` | #f87171 | Error, critical, overdue |

**Typography:** Inter font family (or system font stack as fallback). Sizes follow a modular scale — 11px labels, 13px body, 15px subheadings, 20px+ hero numbers.

**Components:** shadcn/ui as the base, fully customized with the above tokens. Every component we use is copy-pasted into `components/ui/` — no external library dependency.

---

## 5. Command Center

The home screen. The "30-second test" — agent opens the app, knows exactly what to do next.

**URL:** `/` (authenticated dashboard root)

**Layout:** Single page, top-to-bottom priority stack. No tabs.

### 5.1 Jarvis Briefing Bar
- Position: top of page, full width
- One-line proactive insight from Jarvis + expandable detail
- Not a chatbot — a morning briefing that updates throughout the day
- Examples: "Chen appraisal due tomorrow — call the appraiser" / "3 new hot leads from Zillow overnight"
- Click expands into the Jarvis sidebar (right panel) with full context and quick actions
- Data source: `jarvis_insights` table, filtered to `urgency = 'critical'` or most recent

### 5.2 KPI Row
- 4 metric cards in a horizontal row
- **Pipeline Value** — sum of `deals.contract_price` where `status = 'active'`, with month-over-month trend
- **Active Deals** — count of active deals, with "X closing this month" subtitle
- **Hot Leads** — count of contacts where `stage = 'hot'`, with "X new today" subtitle
- **Avg Deal Health** — mean of `deals.health_score` for active deals, with progress bar visualization
- Each metric: large number, small label above, trend/subtitle below. No charts.

### 5.3 Deals Needing Attention
- Table/list sorted by urgency: red (critical) → yellow (warning) → green (on track)
- Each row: deal name (property address), one-line issue description, severity badge
- Data source: active deals with `health_score < 70` or overdue milestones, enriched with latest `jarvis_insights`
- Click navigates to deal detail

### 5.4 Today's Tasks
- Checkbox list combining AI-generated tasks and manually added tasks
- Jarvis suggests tasks based on: deal milestone deadlines, follow-up cadence for contacts, lead temperature changes
- Agent can dismiss, complete, snooze, or add their own tasks
- Completed tasks persist (struck through) until end of day

### 5.5 Jarvis Sidebar
- Right-side panel, collapsible, available on every page within `(dashboard)/layout.tsx`
- Context-aware: content changes based on which page/deal/contact the agent is viewing
- On Command Center: prioritized daily briefing with quick actions
- On Deal page: deal-specific risks, suggested next steps, stakeholder insights
- Bottom: text input for natural language commands ("text all clients who closed last April")
- Not the primary interaction model — proactive suggestions and quick actions are primary

**What's NOT on Command Center:** Module navigation clutter, marketing content, onboarding wizards, feature announcements. Sidebar handles navigation.

---

## 6. Deal Management

The stickiness engine. Once agents track deals here, switching costs are enormous.

### 6.1 Deal List View

**URL:** `/deals`

- Table layout (not cards) — agents manage 5-20+ active deals and need scannable density
- Columns: property address, client name, health score (color-coded dot), days to close, next milestone, assigned agent
- Default sort: health score ascending (worst first)
- Filters: status (active/pending/closed/archived), date range, health threshold
- "Add Deal" button → modal with two paths: manual entry form OR PDF upload zone for contract parsing

### 6.2 Deal Detail View

**URL:** `/deals/[id]`

**Header:** Property address, client name, deal value, health score badge, days remaining countdown

**Left column (~60%):** Deal Timeline
- Vertical milestone tracker
- Pre-built milestone templates by deal type:

**Buyer deal milestones:**
1. Contract Executed
2. Earnest Money Due
3. Option Period End
4. Inspection Complete
5. Appraisal Ordered
6. Appraisal Due
7. Financing Approval Deadline
8. Title Commitment Due
9. Survey Due
10. Final Walkthrough
11. Clear to Close
12. Projected Close Date

**Seller deal milestones:**
1. Contract Executed
2. Earnest Money Received
3. Option Period End
4. Inspection — Repair Negotiations
5. Appraisal
6. Buyer Financing Status
7. Title Clear
8. Final Walkthrough
9. Projected Close Date

**Each milestone has:**
- Name (from template or custom)
- Date (required)
- Status: upcoming / complete / overdue / at-risk
- Notes field (optional)
- "Add to Calendar" button — generates .ics file or syncs directly via Google Calendar / Outlook API
- Bulk "Sync all to calendar" at the deal level
- Default reminders: 3 days before + 1 day before + morning-of for critical milestones
- Reminder cadence configurable per agent in settings
- Calendar events auto-update when dates change in ROI+ (requires OAuth connection)

**Overdue logic:** If today passes a milestone date and it's not complete → auto-flags overdue → turns red on timeline → triggers Jarvis alert → tanks health score → in-app notification

**Custom milestones:** Agent can add any milestone at any position (HOA doc review, septic inspection, roof cert, etc.). Custom milestones behave identically to template milestones.

**Right column (~40%):** Activity Feed + Stakeholders

**Activity Feed:** Chronological log of all activity on the deal — notes, emails, texts, status changes, Jarvis alerts, document uploads. Both agents and Jarvis write to this feed. Each entry shows author (user avatar or Jarvis icon), timestamp, and content.

**Stakeholder Panel:** Collapsible section listing all deal parties:
- Roles: buyer, seller, buyer's agent, seller's agent, lender, title company, inspector, appraiser, attorney, other
- Each: name, email, phone, company, last activity date
- Jarvis flags stakeholders who've gone silent (no activity in X days)

### 6.3 Contract Parsing

- Agent uploads a PDF from the deal creation modal or deal detail page
- Server-side API route sends PDF to Claude API with a structured Zod output schema
- Extracts: parties, property address, contract price, option period dates, financing deadline, closing date, contingencies, earnest money details
- Auto-populates deal fields, timeline milestones, and stakeholder list
- **Agent reviews and confirms before saving** — parsed data shows in a review screen, never auto-saves without confirmation
- Initial support: TREC forms (Texas). Expand to other state forms over time.

### 6.4 Health Score Engine

- Calculated via Supabase Edge Function, runs daily at 2 AM agent-local-time
- Also recalculates on-demand when deal data changes (milestone completed, activity added)
- Factors:
  - Milestone completion rate (% of past-due milestones completed on time)
  - Days-to-close trajectory (on track vs slipping)
  - Stakeholder responsiveness (last activity date for each stakeholder)
  - Document completeness (required docs uploaded vs missing)
  - Jarvis risk flags (lender silence, appraisal gap risk, etc.)
- Score 0-100: green (70-100), yellow (40-69), red (0-39)
- Score changes trigger `jarvis_insights` entries — "Garcia deal dropped from 72 to 54: lender hasn't responded in 5 days"

### 6.5 Client Portal

**URL:** `/portal/[slug]` — public, no authentication required

- Shareable link agents send to clients
- Simplified, reassuring view: deal progress bar, upcoming milestones in plain language, agent contact info
- Branded with agent's name, photo, and organization branding — not ROI+ branding
- Read-only. No sensitive financial data exposed (no contract price, no earnest money amounts)
- Slug is a unique random string per deal, stored in `deals.client_portal_slug`

---

## 7. Jarvis AI Layer

Not a module with its own pages. A service layer that every module calls. Two halves: intelligence (read) and workflows (write).

### 7.1 Intelligence — Proactive Insights

**Generation:** Supabase Edge Function runs every 2 hours during business hours (8 AM - 8 PM agent-local-time). Queries all active deals, contacts, and recent activity. Sends batched context to Claude API with structured output schema. Writes `jarvis_insights` rows.

**Delivery:**
- Command Center briefing bar (most urgent insight)
- Deal detail page (deal-specific alerts)
- In-app notification badges
- Push notifications (when mobile is built)

**Insight types:**
- Deal risk alerts (milestone overdue, stakeholder silent, health score drop)
- Follow-up reminders (contact hasn't been reached in X days)
- Opportunity flags (lead score increased, new inquiry from hot source)
- Performance nudges (conversion rates, activity streaks)

### 7.2 Quick Actions

Jarvis suggests one-click actions attached to insights:
- "Draft check-in email to Garcia's lender" → generates email → agent reviews → send
- "Schedule follow-up call with Chen" → adds to task list with suggested time
- "Mark milestone complete" → updates deal timeline
- "Add note to deal" → opens note editor with pre-filled context

Every action requires agent confirmation. No fully autonomous actions in v1.

### 7.3 Workflows — Execution Engine

Agent gives natural language instruction → Jarvis builds execution plan → shows preview → agent approves → Jarvis executes.

**Workflow pipeline:**

1. **Intent Parser** — Claude API call converts natural language → structured workflow definition:
   ```json
   {
     "target_query": { "type": "past_client", "close_date_range": "2025-04-01/2025-04-30" },
     "action": "send_text",
     "message_intent": "anniversary check-in",
     "channel": "text"
   }
   ```

2. **Query Builder** — Translates target_query into a Supabase query against contacts/deals. Returns matched contacts with relevant context.

3. **Message Generator** — For each matched contact, Claude generates a personalized message using contact history, deal details, and the agent's communication style.

4. **Preview & Approval UI** — Full-screen review:
   - Total recipients count
   - Sample of 3-5 generated messages (full list expandable)
   - Per-contact: name, phone/email, generated message, edit button, remove button
   - "Approve & Send All" / "Edit" / "Cancel" actions
   - Agent can edit individual messages before approving

5. **Execution Engine** — Dispatches approved messages via `lib/messaging/dispatch.ts`. Handles rate limiting (1 msg/second for SMS), delivery tracking, error recovery. Logs all sent messages to `message_queue` and `activities`.

**Built-in workflow templates:**
1. Close Anniversary — "Text/email clients who closed X months/years ago"
2. Lead Follow-Up — "Reach out to leads from [timeframe] who haven't scheduled"
3. Stale Lead Revival — "Contact leads untouched in X days"
4. Market Update Blast — "Send market stats to contacts in [area]"
5. Listing Alert — "Notify buyers in [area/price] about new listing"
6. Holiday/Seasonal Check-in — "Send [holiday] greetings to [segment]"
7. Review Request — "Ask recent closes for Google/Zillow review"
8. Open House Invite — "Invite leads in [area] to open house"
9. Price Reduction Notice — "Notify interested buyers about price drop"
10. Referral Ask — "Reach out to past clients for referrals"

**Scheduling:**
- Workflows can run once (immediate) or on a recurring schedule (cron)
- Recurring examples: "Every year on close anniversary" / "Every Monday, text unscheduled leads from last week"
- Scheduled workflows generate previews before each run
- Agent can enable "auto-approve" on trusted templates after reviewing first few runs

### 7.4 Claude API Integration Pattern

- All Claude calls route through `lib/jarvis/` — single service layer
- Every call uses structured outputs (Zod → JSON Schema) for typed, reliable responses
- System prompts versioned in `lib/jarvis/prompts/` — not hardcoded
- Context builder in `lib/jarvis/context-builder.ts` assembles relevant data per request type
- Token budgets enforced per call to control costs
- Caching: deal insights cached 1 hour, contact summaries cached 24 hours
- Rate limiting per user to prevent abuse
- Model routing: Haiku for classification, Sonnet for generation, Opus for complex contract parsing
- Target: under $3/user/month in AI costs

---

## 8. Integrations Hub (Nucleus)

**URL:** `/settings/integrations`

Central hub where agents connect all external accounts. Powers automation across the platform.

### 8.1 Supported Integrations (MVP)

**Email:**
- Google (Gmail) — OAuth 2.0
- Microsoft (Outlook/365) — OAuth 2.0
- Capabilities: read inbox (filtered to known contacts), send on behalf of agent, track opens, thread emails into deal/contact activity feeds
- Jarvis can draft and send emails through agent's real address

**CRM:**
- Follow Up Boss — API key + webhook (first adapter)
- Each CRM adapter implements a common `CRMAdapter` interface
- Extensible to KVCore, LionDesk, Sierra Interactive, Chime

**Calendar:**
- Google Calendar — OAuth 2.0
- Microsoft Outlook Calendar — OAuth 2.0
- Capabilities: milestone sync, appointment booking, availability checks

**Communication (for native SMS):**
- Twilio integration for sending texts directly from ROI+
- Or sync through connected CRM's messaging (FUB text sending)

### 8.2 CRM Sync Architecture

```typescript
interface CRMAdapter {
  fetchContacts(since?: Date): Promise<Contact[]>
  pushContact(contact: Contact): Promise<void>
  fetchActivities(contactId: string, since?: Date): Promise<Activity[]>
  pushActivity(contactId: string, activity: Activity): Promise<void>
  handleWebhook(payload: unknown): SyncEvent
}
```

**Sync behavior:**
- **Initial import:** Pull all contacts from CRM, deduplicate by email + phone, map into ROI+ `contacts` table
- **Ongoing sync:** Bi-directional. ROI+ is system of record — ROI+ wins on conflict (configurable)
- **Frequency:** Webhooks for real-time (FUB supports this). 15-minute polling as fallback.
- **Visibility:** Each integration shows last sync time, health status, error count in the hub
- **Field mapping:** Standard fields auto-map. Custom CRM fields → `contacts.metadata` JSONB. Agent can configure custom mappings.

### 8.3 Email Integration (Deeper Than Sync)

- **Inbox visibility:** Jarvis reads incoming emails involving known contacts or deal stakeholders only — not the agent's entire inbox
- **Auto-threading:** Emails appear in the relevant contact's or deal's activity feed automatically
- **Send as agent:** Jarvis workflows send from the agent's real email address. Recipient sees the agent, not ROI+.
- **Draft & approve:** Jarvis drafts → review queue → agent approves → sends from their Gmail/Outlook
- **Email parsing:** Emails from lenders/title on active deals get parsed by Jarvis for status updates. "Lender sent conditional approval" surfaces as a deal insight.

### 8.4 Security

- OAuth tokens encrypted via Supabase Vault
- Email body content accessible only to owning user (RLS)
- Jarvis only reads emails involving known contacts
- Agent can revoke any integration instantly
- No credentials pass through frontend — all OAuth flows complete server-side

---

## 9. Data Model

### Core Tables

**users**
- id, email, full_name, phone, avatar_url
- organization_id (FK)
- role: 'agent' | 'team_lead' | 'admin'
- timezone, preferences (JSONB)
- subscription_tier: 'pro' | 'team' | 'elite'
- jarvis_style (JSONB) — learned communication style and tone preferences

**organizations**
- id, name, branding (JSONB — logo URL, colors for client portal)
- owner_id (FK → users)
- plan, seat_count

**contacts**
- id, organization_id
- first_name, last_name, email, phone
- type: 'lead' | 'client' | 'past_client' | 'sphere' | 'vendor'
- source: 'zillow' | 'realtor' | 'sphere' | 'referral' | 'fsbo' | 'expired' | 'manual'
- lead_score (0-100, AI-calculated)
- stage: 'new' | 'hot' | 'warm' | 'nurture' | 'archive' | 'client' | 'past_client'
- tags (text[])
- ai_summary (text) — Jarvis-generated contact brief
- last_contacted_at, next_follow_up_at
- external_crm_id, external_crm_source — for CRM sync mapping
- metadata (JSONB) — flexible fields per source

**deals**
- id, organization_id, agent_id (FK → users)
- type: 'buyer' | 'seller' | 'dual'
- status: 'active' | 'pending' | 'closed' | 'fallen_through' | 'archived'
- property_address, city, state, zip
- contract_price, earnest_money, option_fee
- contract_date, projected_close_date, actual_close_date
- health_score (0-100)
- client_contact_id (FK → contacts)
- client_portal_slug (unique)
- parsed_contract_data (JSONB) — raw Claude extraction output

**deal_milestones**
- id, deal_id (FK)
- name: 'contract_executed' | 'earnest_money' | 'option_period_end' | 'inspection_complete' | 'appraisal_ordered' | 'appraisal_due' | 'financing_deadline' | 'title_commitment' | 'survey_due' | 'final_walkthrough' | 'clear_to_close' | 'projected_close' | 'custom'
- label (text) — display name, especially for custom milestones
- milestone_date, completed_at
- status: 'upcoming' | 'complete' | 'overdue' | 'at_risk'
- calendar_synced (boolean), calendar_event_id
- reminder_config (JSONB) — which reminders are set and their cadence
- notes (text)
- is_custom (boolean)
- sort_order (int)

**deal_stakeholders**
- id, deal_id (FK)
- role: 'buyer' | 'seller' | 'buyer_agent' | 'seller_agent' | 'lender' | 'title' | 'inspector' | 'appraiser' | 'attorney' | 'other'
- name, email, phone, company
- last_activity_at

**activities**
- id, organization_id
- entity_type: 'deal' | 'contact'
- entity_id (polymorphic FK)
- activity_type: 'note' | 'email' | 'text' | 'call' | 'milestone_update' | 'jarvis_alert' | 'document_upload' | 'status_change'
- content (text)
- author_type: 'user' | 'jarvis' | 'system'
- author_id
- created_at

**jarvis_insights**
- id, organization_id, user_id
- entity_type, entity_id
- urgency: 'critical' | 'warning' | 'info'
- summary (text — one line), detail (text — expanded)
- suggested_action (JSONB) — action type + parameters
- status: 'active' | 'dismissed' | 'acted_on'
- expires_at

**workflows**
- id, organization_id, created_by (FK → users)
- name, description
- trigger_type: 'manual' | 'scheduled' | 'event'
- schedule (cron expression, nullable)
- query_definition (JSONB) — target audience criteria
- action_type: 'text' | 'email' | 'task' | 'multi'
- message_template (text) — with {{variable}} placeholders
- auto_approve (boolean, default false)
- is_active (boolean)
- last_run_at, next_run_at

**workflow_runs**
- id, workflow_id (FK)
- status: 'pending_approval' | 'approved' | 'executing' | 'completed' | 'cancelled'
- matched_contacts (int), messages_sent (int), errors (int)
- preview_data (JSONB) — generated messages for agent review
- approved_by, approved_at
- completed_at

**message_queue**
- id, workflow_run_id (FK, nullable — null for one-off messages)
- contact_id (FK), channel: 'text' | 'email'
- content (text), subject (text, nullable — for email)
- status: 'queued' | 'sent' | 'delivered' | 'failed' | 'bounced'
- scheduled_for, sent_at
- error_detail (text, nullable)

**integrations**
- id, organization_id, user_id
- provider: 'google' | 'microsoft' | 'fub' | 'kvcore' | 'twilio' | etc.
- type: 'email' | 'crm' | 'calendar' | 'sms' | 'data'
- credentials (encrypted JSONB via Supabase Vault)
- status: 'connected' | 'error' | 'disconnected' | 'syncing'
- last_sync_at, sync_health: 'healthy' | 'degraded' | 'failed'
- config (JSONB) — field mappings, sync direction, frequency
- error_detail (text, nullable)

**sync_log**
- id, integration_id (FK)
- direction: 'inbound' | 'outbound'
- entity_type: 'contact' | 'activity' | 'email' | 'deal'
- records_processed, records_created, records_updated, errors
- started_at, completed_at
- error_details (JSONB, nullable)

**emails**
- id, organization_id, user_id
- contact_id (FK, nullable), deal_id (FK, nullable)
- direction: 'inbound' | 'outbound'
- from_address, to_address, subject
- body_preview (text — first 200 chars), body_html (text)
- thread_id (from Gmail/Outlook API)
- status: 'received' | 'draft' | 'pending_approval' | 'sent' | 'failed'
- source: 'gmail' | 'outlook' | 'jarvis_draft'
- opened_at (nullable)
- created_at

**tasks**
- id, organization_id, user_id
- title, description (nullable)
- source: 'manual' | 'jarvis' | 'workflow'
- related_entity_type (nullable), related_entity_id (nullable)
- status: 'pending' | 'completed' | 'dismissed'
- due_date (nullable)
- completed_at (nullable)
- created_at

### Row Level Security

Every table with `organization_id` gets an RLS policy: users can only read/write rows matching their `organization_id`. The `users` table checks `auth.uid() = id`. Client portal routes use a service role key filtered by `client_portal_slug`.

### Key Indexes

- `contacts`: (organization_id, stage), (organization_id, last_contacted_at), (lead_score)
- `deals`: (organization_id, status), (health_score), (projected_close_date)
- `activities`: (entity_type, entity_id, created_at)
- `deal_milestones`: (deal_id, milestone_date, status)
- `message_queue`: (status, scheduled_for)
- `jarvis_insights`: (organization_id, user_id, status, urgency)
- `emails`: (organization_id, contact_id), (thread_id)
- `tasks`: (organization_id, user_id, status, due_date)

---

## 10. Authentication & Multi-tenancy

**Auth provider:** Supabase Auth
- Email/password + Google OAuth + Microsoft OAuth
- Magic link option

**Onboarding flow:**
1. Sign up → create organization (solo) or accept team invite
2. Connect CRM (optional, skippable)
3. Connect email (optional, skippable)
4. Connect calendar (optional, skippable)
5. Import contacts (if CRM connected) or add manually
6. Land on Command Center

**Multi-tenancy:** Organization-based. Every data row has `organization_id`. RLS enforces isolation. Solo agents = organization with 1 seat. Teams = organization with multiple seats.

---

## 11. Subscription Tiers

| Feature | Pro ($149/mo) | Team ($129/seat, min 3) | Elite ($249/mo) |
|---|---|---|---|
| Active deals | 20 | Unlimited | Unlimited |
| Contacts | 1,000 | 5,000/seat | Unlimited |
| Jarvis insights/day | 50 | 50/seat | Unlimited |
| Jarvis workflows/mo | 20 | 20/seat | Unlimited |
| Auto-prospecting bot | — | — | Yes |
| CRM integrations | 1 | Unlimited | Unlimited |
| Email integration | Yes | Yes | Yes |
| Client portal | Branded | Branded | White-label |
| Team analytics | — | Yes | Yes |
| Role-play scenarios | 10 | All + leaderboard | All + custom |
| Listing studio | 10/mo | Unlimited | Unlimited |

**Enforcement:** Server-side middleware checks `users.subscription_tier` on gated API routes. Soft limits with upgrade prompts — features visible but grayed out at lower tiers.

**Billing:** Stripe. Monthly billing, annual at 20% discount. Founding member pricing locked 12 months.

---

## 12. What's Deferred

### Month 2-3
- Prospecting Engine (AI lead scoring, automated outreach, pipeline stages, FUB sync for prospecting)
- Role-Play Lab (NEPQ scenarios, AI scoring, voice simulation via ElevenLabs)
- Listing Studio (MLS descriptions, social content, open house materials)

### Month 4-6
- Auto-Prospecting Bot (Elite tier — autonomous outbound agent, porting Isaiah logic)
- Jarvis voice interface (ElevenLabs hands-free interaction)
- Team analytics dashboard
- Additional CRM adapters (KVCore, LionDesk, Sierra Interactive, Chime)
- ATTOM data enrichment

### Month 7-12
- Native mobile app (iOS + Android)
- ML deal outcome predictor
- Brokerage tier / white-label platform
- ROI ecosystem integrations (Recruit, Academy)
- Mapbox geographic farming maps

---

## 13. Success Criteria for MVP

The MVP is successful when:
1. An agent can sign up, connect their Gmail and FUB, and see their contacts populated in ROI+
2. An agent can create a deal (manually or via contract PDF upload) and track it through milestones
3. All deal milestones sync to Google Calendar with reminders
4. Jarvis surfaces proactive insights on the Command Center (deal risks, follow-up reminders)
5. An agent can say "text all my clients who closed last April" and Jarvis builds, previews, and executes the workflow
6. The client portal shows a clean, branded deal progress view to clients
7. Light/dark mode both work at Stripe/Vercel quality level
8. All data is isolated per organization via RLS
9. The whole experience feels fast — sub-200ms page transitions, real-time updates via Supabase Realtime
