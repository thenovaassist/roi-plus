# Jarvis Actions & Workflows — Design Spec

**Date:** 2026-04-15
**Status:** Approved
**Author:** Brainstorming session — Claude + Chato

---

## 1. Overview

Wire Jarvis as a full voice-to-action operating system. The agent speaks naturally, Jarvis understands the intent, asks follow-up questions if needed, executes the action against ROI+ data, and confirms via voice. 37 actions across 8 categories covering deal management, contacts, tasks, messaging, calendar, outreach, intelligence, and general conversation.

Also: build the Settings/Integrations page where agents connect their Gmail, Twilio, CRM, and Calendar accounts — and a universal CSV contact import for CRM-agnostic onboarding.

---

## 2. Architecture — 3-Layer Pipeline

**Layer 1: Voice Input → Intent**
- ElevenLabs agent (agent_4101kpbp0pykey1re33v0qrfdq2x) captures speech, transcribes it
- Transcript hits `/api/jarvis/chat` endpoint
- Claude parses natural language into a structured action using the voice system prompt
- If info is missing, Claude asks one follow-up question (multi-turn conversation)
- Claude returns JSON: `{ message, action: { type, data, complete }, follow_up_needed }`

**Layer 2: Intent → Execution**
- `lib/jarvis/action-executor.ts` is the central dispatcher
- Receives the parsed action from Layer 1
- Routes to the appropriate handler function via a registry map
- Each handler validates input, calls existing Supabase mutations, returns `ActionResult`
- Handlers check `integrations` table before using external services (Gmail, Twilio, etc.)
- If integration not connected: graceful degradation — create a task or queue the intent instead

**Layer 3: Result → Voice Response**
- Action result returns to the chat endpoint
- Chat endpoint returns the result + Jarvis's spoken message
- ElevenLabs speaks the confirmation to the agent
- Frontend invalidates TanStack Query caches so UI updates immediately

**Single gateway principle:** Voice, text input, sidebar buttons, scheduled jobs — everything goes through the action executor. One place to add actions, one place for logging, one place for permissions.

---

## 3. Action Catalog — 37 Actions, 8 Categories

### Category 1: Deal Management (10 actions)

| # | Action | Voice Example | Handler |
|---|--------|--------------|---------|
| 1 | `CREATE_DEAL` | "Create a deal for John Doe at 123 Main St for 350k" | Creates contact + deal + milestone templates + activity log |
| 2 | `UPDATE_DEAL` | "Update the Chen deal price to 375k" | Updates deal fields (price, dates, status) |
| 3 | `GET_DEAL_STATUS` | "What's the status on the Dyer Street deal?" | Fetches deal + milestones + health score, returns summary |
| 4 | `SEARCH_DEALS` | "Show me all my active deals" / "Find the deal on Cabana Del Sol" | Queries deals by address, client name, or status filter |
| 5 | `COMPLETE_MILESTONE` | "Mark the appraisal as done on the Chen deal" | Sets milestone status=complete, completed_at=now |
| 6 | `ADD_MILESTONE` | "Add an HOA review milestone to the Garcia deal for next Friday" | Creates custom milestone with date |
| 7 | `SET_MILESTONE_DATE` | "Set the option period end to April 25th on the Dyer deal" | Updates milestone_date on existing milestone |
| 8 | `ADD_STAKEHOLDER` | "Add ABC Mortgage as the lender on the Chen deal, contact is Mike at 915-555-0123" | Creates stakeholder with role, name, contact info |
| 9 | `ADD_NOTE` | "Add a note to the Garcia deal: lender confirmed conditional approval today" | Creates activity with type=note, author_type=user |
| 10 | `CLOSE_DEAL` | "Close out the Ortiz deal, we closed today at 340k" | Sets status=closed, actual_close_date=today, updates price if given |

**Required data per action:**

`CREATE_DEAL`: client_first_name (required), client_last_name, property_address (required), city, state, zip, type (buyer/seller/dual, default buyer), contract_price, projected_close_date, contract_date

`UPDATE_DEAL`: deal_id or deal_search (address/client to find it), plus any fields to update

`GET_DEAL_STATUS`: deal_id or deal_search

`SEARCH_DEALS`: query (address/name) or status filter or "all"

`COMPLETE_MILESTONE`: deal_id or deal_search, milestone_name or milestone_label

`ADD_MILESTONE`: deal_id or deal_search, label (required), milestone_date, notes

`SET_MILESTONE_DATE`: deal_id or deal_search, milestone_name or milestone_label, date (required)

`ADD_STAKEHOLDER`: deal_id or deal_search, role (required), name (required), email, phone, company

`ADD_NOTE`: deal_id or deal_search, content (required)

`CLOSE_DEAL`: deal_id or deal_search, actual_close_date (default today), final_price

### Category 2: Contact Management (5 actions)

| # | Action | Voice Example | Handler |
|---|--------|--------------|---------|
| 11 | `CREATE_CONTACT` | "Add a new lead: Sarah Johnson, Zillow inquiry, 915-555-4567" | Creates contact with type, source, stage |
| 12 | `SEARCH_CONTACTS` | "Find me all my hot leads" / "Look up the Garcias" | Queries contacts by name, stage, source, tags |
| 13 | `UPDATE_CONTACT` | "Move Sarah Johnson to warm stage" / "Tag the Garcias as past client" | Updates contact fields (stage, tags, type) |
| 14 | `GET_CONTACT_INFO` | "What's Mike Chen's phone number?" | Fetches contact details |
| 15 | `LOG_CONTACT_ACTIVITY` | "Log that I called Sarah Johnson, she's interested in a showing" | Creates activity on contact with type=call/note |

### Category 3: Task Management (4 actions)

| # | Action | Voice Example | Handler |
|---|--------|--------------|---------|
| 16 | `CREATE_TASK` | "Remind me to call the appraiser tomorrow at 10am" | Creates task with title, due_date, source=jarvis, optional deal link |
| 17 | `COMPLETE_TASK` | "Mark the Garcia lender follow-up as done" | Sets task status=completed, completed_at=now |
| 18 | `GET_TASKS` | "What's on my to-do list today?" / "What tasks are overdue?" | Queries tasks by status, due_date, related deal |
| 19 | `DISMISS_TASK` | "Remove the Ortiz closing docs task, already handled" | Sets task status=dismissed |

### Category 4: Messaging (3 actions)

| # | Action | Voice Example | Handler |
|---|--------|--------------|---------|
| 20 | `SEND_TEXT` | "Text the Garcias and let them know the appraisal came back fine" | Looks up contact, composes message, sends via Twilio (or queues if not connected) |
| 21 | `DRAFT_EMAIL` | "Draft an email to Mike Chen's lender asking for a status update" | Composes email draft, saves to emails table with status=draft for review |
| 22 | `SEND_BULK_MESSAGE` | "Text all clients who closed last April with a check-in" | Creates workflow_run, generates previews for matched contacts, queues for approval |

**Messaging graceful degradation:**
- Twilio connected → send immediately, return "Sent!"
- Twilio NOT connected → create task "Send text to Garcia: [content]", return "I've added that to your tasks. Connect Twilio in Settings to send texts directly."
- Email connected (Gmail/Outlook) → save as draft, return "Draft saved. Review and send from your email."
- Email NOT connected → create task with email content, return "I've saved the draft as a task. Connect your email in Settings to send directly."
- Bulk messages ALWAYS go through preview/approval flow (never auto-send bulk)

### Category 5: Scheduling & Calendar (5 actions)

| # | Action | Voice Example | Handler |
|---|--------|--------------|---------|
| 29 | `ADD_TO_CALENDAR` | "Add the Chen showing to my calendar for Thursday at 2pm" | Creates calendar event via Google/Outlook API (or generates .ics download) |
| 30 | `SYNC_MILESTONES_TO_CALENDAR` | "Sync all milestones on the Dyer deal to my calendar" | Bulk creates calendar events for all dated milestones on a deal |
| 31 | `SCHEDULE_SHOWING` | "Schedule a showing at 6724 Cabana Del Sol for Saturday at 11am with the Garcias" | Creates calendar event + creates task + optionally texts the client |
| 32 | `CHECK_SCHEDULE` | "What do I have going on today?" / "Am I free Thursday afternoon?" | Queries Google/Outlook calendar API for events (or returns "Connect calendar in Settings") |
| 33 | `SET_REMINDER` | "Remind me to follow up with the title company on Friday" | Creates a task with due_date=Friday, source=jarvis |

**Calendar graceful degradation:**
- Calendar connected → create event via API, return confirmation
- Calendar NOT connected → generate .ics download link OR create task with date, return "I've set a reminder for you. Connect your calendar in Settings for automatic sync."

### Category 6: Outreach & Follow-ups (4 actions)

| # | Action | Voice Example | Handler |
|---|--------|--------------|---------|
| 34 | `REMIND_CLIENTS_OF_EVENT` | "Reach out to everyone on today's home tour list and remind them" | Queries contacts linked to today's showings/events, drafts personalized messages, queues for approval |
| 35 | `FOLLOW_UP_SEQUENCE` | "Follow up with all the leads from last week's open house" | Queries contacts by source/date, creates workflow_run with outreach messages |
| 36 | `CHECK_IN_PAST_CLIENTS` | "Send a check-in to all clients who closed in Q1" | Queries past_client contacts by close date range, creates workflow_run |
| 37 | `BIRTHDAY_ANNIVERSARY_OUTREACH` | "Send happy anniversary messages to clients who closed this month last year" | Queries contacts by deal close month, creates personalized workflow_run |

**All outreach actions go through the workflow preview/approval pattern:**
1. Jarvis identifies the target contacts
2. Claude generates personalized messages for each
3. Preview saved to workflow_runs table with status=pending_approval
4. Agent reviews in the UI (or Jarvis reads back the count: "Found 8 clients. Want me to send?")
5. Agent approves → messages dispatched via connected channel (text/email)

### Category 7: Intelligence (4 actions)

| # | Action | Voice Example | Handler |
|---|--------|--------------|---------|
| 23 | `GET_PIPELINE_STATS` | "What's my total pipeline value?" / "How many deals am I working?" | Aggregates deal data: count, total value, avg health, by status |
| 24 | `GET_INSIGHTS` | "What needs my attention today?" / "Any deals at risk?" | Reads active jarvis_insights, returns top items by urgency |
| 25 | `RUN_ANALYSIS` | "Analyze all my deals and tell me what's concerning" | Triggers full insight generation (same as refresh button), returns results |
| 26 | `GET_DEAL_HEALTH` | "How healthy is the Chen deal?" / "Which deals are at risk?" | Returns health scores, flags deals below 70 |

### Category 8: General (2 actions)

| # | Action | Voice Example | Handler |
|---|--------|--------------|---------|
| 27 | `MARKET_QUESTION` | "What's the average price per sqft in Northeast El Paso?" | Claude answers from knowledge (future: ATTOM data enrichment) |
| 28 | `GENERAL_CHAT` | Anything else | Claude responds conversationally, no database action |

---

## 4. Action Executor Architecture

### File Structure

```
roi-plus/lib/jarvis/
├── action-executor.ts           # Central dispatcher + registry
├── action-types.ts              # ActionResult, ActionContext, registry types
├── handlers/
│   ├── deal-handlers.ts         # Actions 1-10
│   ├── contact-handlers.ts      # Actions 11-15
│   ├── task-handlers.ts         # Actions 16-19
│   ├── messaging-handlers.ts    # Actions 20-22
│   ├── calendar-handlers.ts     # Actions 29-33
│   ├── outreach-handlers.ts     # Actions 34-37
│   ├── intel-handlers.ts        # Actions 23-26
│   └── general-handlers.ts      # Actions 27-28
└── voice-prompts.ts             # Updated with all 37 actions documented for Claude
```

### Core Types

```typescript
interface ActionContext {
  userId: string;
  organizationId: string;
  supabase: SupabaseClient;  // Service role client for server-side execution
}

interface ActionResult {
  success: boolean;
  message: string;           // Human-readable, Jarvis speaks this
  data?: Record<string, unknown>;
  follow_up?: string;        // Additional thing Jarvis should say
}

type ActionHandler = (
  data: Record<string, unknown>,
  context: ActionContext
) => Promise<ActionResult>;

// Registry is a simple map
const actionRegistry: Record<string, ActionHandler> = {
  CREATE_DEAL: dealHandlers.createDeal,
  UPDATE_DEAL: dealHandlers.updateDeal,
  // ... all 37 actions
};
```

### Deal Search Resolution

Many actions reference a deal by description rather than ID ("the Chen deal", "the one on Dyer Street"). The executor needs a **deal resolver** that:

1. If `deal_id` is provided → use it directly
2. If `deal_search` is provided → search deals by:
   - Property address (ilike match)
   - Client name (join contacts, match first_name or last_name)
3. If exactly 1 match → use it
4. If multiple matches → return them to Jarvis: "I found 3 deals. Which one — 123 Main St, 456 Oak Ave, or 789 Elm?"
5. If no matches → "I couldn't find a deal matching that. Can you be more specific?"

```typescript
async function resolveDeal(
  data: Record<string, unknown>,
  context: ActionContext
): Promise<{ deal_id: string } | { ambiguous: DealSummary[] } | { not_found: true }>
```

Same pattern for contact resolution.

---

## 5. Chat Endpoint

**`/api/jarvis/chat` (POST)**

Request body:
```json
{
  "messages": [
    { "role": "user", "content": "Create a deal for John Doe at 6724 Cabana Del Sol for 390k" },
    { "role": "assistant", "content": "{...previous response...}" }
  ]
}
```

Response:
```json
{
  "message": "Got it — new buyer deal for John Doe at 6724 Cabana Del Sol, $390K. Deal created with 12 milestones. Want me to open it?",
  "action": {
    "type": "CREATE_DEAL",
    "data": { "client_first_name": "John", "client_last_name": "Doe", "property_address": "6724 Cabana Del Sol", "contract_price": 390000, "type": "buyer" },
    "complete": true
  },
  "action_result": {
    "success": true,
    "message": "Deal created for John Doe at 6724 Cabana Del Sol",
    "data": { "deal_id": "uuid-here" }
  },
  "follow_up_needed": false
}
```

Multi-turn example (missing info):
```
User: "Create a deal for the Garcias"
Jarvis: { "message": "Sure — what's the property address?", "action": { "type": "CREATE_DEAL", "data": { "client_first_name": "Garcia" }, "complete": false }, "follow_up_needed": true }

User: "6724 Cabana Del Sol, 390k"
Jarvis: { "message": "Buyer or seller deal?", "action": { "type": "CREATE_DEAL", "data": { "client_first_name": "Garcia", "property_address": "6724 Cabana Del Sol", "contract_price": 390000 }, "complete": false }, "follow_up_needed": true }

User: "Buyer"
Jarvis: { "message": "Deal created! Garcia, buyer, 6724 Cabana Del Sol, $390K with 12 milestones.", "action": { "type": "CREATE_DEAL", "data": { ... all fields ... }, "complete": true }, "action_result": { "success": true, ... }, "follow_up_needed": false }
```

---

## 6. ElevenLabs Agent Integration

The ElevenLabs agent (agent_4101kpbp0pykey1re33v0qrfdq2x) handles the voice pipeline. We connect it to our action system via **client tools** defined in the `@elevenlabs/react` SDK.

Each client tool maps to our `/api/jarvis/chat` endpoint. When the ElevenLabs agent decides an action is needed, it calls the tool, which hits our API, executes the action, and returns the result for the agent to speak.

Alternatively, if ElevenLabs agent is configured with its own LLM, we can configure it to call our API as a webhook/tool. The key is that ALL action execution goes through our `/api/jarvis/chat` → action-executor pipeline.

---

## 7. Settings & Integrations Page

**URL:** `/settings/integrations`

### Integration Cards

Each integration is a card showing: service icon, name, status badge, connect/disconnect button, and configuration options.

**Integrations to support:**

| Service | Type | Auth | What it unlocks |
|---|---|---|---|
| Google (Gmail + Calendar) | email + calendar | OAuth 2.0 | Send/read email, calendar events, schedule check |
| Microsoft (Outlook + Calendar) | email + calendar | OAuth 2.0 | Same as Google for Microsoft users |
| Twilio | sms | API Key + Phone # | Send texts directly from ROI+ |
| Follow Up Boss | crm | API Key | Bi-directional contact sync |
| KVCore | crm | API Key | Contact sync (stub, built on demand) |
| LionDesk | crm | OAuth | Contact sync (stub) |
| Sierra Interactive | crm | API Key | Contact sync (stub) |

### Integration Status in Database

Uses existing `integrations` table:
```sql
integrations (
  id, organization_id, user_id,
  provider: 'google' | 'microsoft' | 'fub' | 'twilio' | 'kvcore' | 'liondesk' | 'sierra',
  type: 'email' | 'crm' | 'calendar' | 'sms',
  credentials: jsonb (encrypted),
  status: 'connected' | 'error' | 'disconnected',
  config: jsonb,
  last_sync_at, sync_health
)
```

### Graceful Degradation Pattern

Every handler that needs an external service calls:
```typescript
async function getIntegration(
  context: ActionContext,
  type: 'email' | 'sms' | 'calendar' | 'crm'
): Promise<Integration | null>
```

If null → handler creates a task/queue entry instead and returns a helpful message directing the agent to Settings.

---

## 8. CRM Adapter System + Contact Import

### Adapter Interface

```typescript
interface CRMAdapter {
  fetchContacts(since?: Date): Promise<Contact[]>
  pushContact(contact: Contact): Promise<void>
  fetchActivities(contactId: string, since?: Date): Promise<Activity[]>
  pushActivity(contactId: string, activity: Activity): Promise<void>
  handleWebhook(payload: unknown): SyncEvent
}
```

### File Structure

```
roi-plus/lib/crm/
├── interface.ts              # CRMAdapter interface
├── adapters/
│   ├── fub.ts                # Follow Up Boss (first real adapter)
│   ├── kvcore.ts             # Stub
│   ├── liondesk.ts           # Stub
│   ├── sierra.ts             # Stub
│   └── csv.ts                # CSV/Excel import adapter (universal)
└── sync.ts                   # Sync orchestrator
```

### Universal CSV Import

Always available on the Settings page regardless of CRM connection:

1. Upload CSV or Excel file
2. Column mapping UI: first_name, last_name, email, phone, tags, source, stage, address
3. Preview imported data (show first 10 rows)
4. Deduplicate against existing contacts (match by email + phone)
5. Assign default tags/stage to the import batch
6. Import → creates contacts in ROI+ `contacts` table
7. Success message: "Imported 247 contacts. 12 duplicates skipped."

---

## 9. Voice System Prompt

The system prompt sent to Claude for voice conversations must document ALL 37 actions with their required/optional fields. Claude uses this to:

1. Identify which action the user is requesting
2. Know what data is required vs optional
3. Ask follow-up questions for missing required fields
4. Format the action data correctly for the executor

The prompt includes:
- List of all action types with descriptions
- Required and optional fields for each
- Examples of natural language → action mapping
- Rules for multi-turn conversation (ask ONE question at a time)
- Rules for deal/contact resolution (search by name/address)
- Date calculation instructions (relative dates → absolute)
- Tone guidelines (professional, concise, 1-3 sentences max)

---

## 10. What's Built Now vs. What This Spec Adds

### Already exists (reuse):
- Deal CRUD: createDeal, updateDeal, deleteDeal (lib/deals/actions.ts)
- Milestone CRUD: createMilestone, updateMilestone, completeMilestone, deleteMilestone
- Stakeholder CRUD: createStakeholder, deleteStakeholder
- Activity notes: addActivityNote
- Deal queries: fetchDeals, fetchDeal, fetchMilestones, fetchStakeholders, fetchActivities
- Insight generation: generateInsights, buildDealContexts
- Jarvis sidebar with Insights + Voice tabs
- ElevenLabs voice component

### New code this spec requires:
- `lib/jarvis/action-executor.ts` — central dispatcher
- `lib/jarvis/action-types.ts` — shared types
- `lib/jarvis/handlers/*.ts` — 8 handler modules (37 action functions)
- `lib/jarvis/voice-prompts.ts` — updated with full 37-action prompt
- `app/api/jarvis/chat/route.ts` — conversational chat endpoint
- `lib/crm/interface.ts` + `adapters/csv.ts` — CRM adapter interface + CSV import
- `app/(dashboard)/settings/integrations/page.tsx` — integrations settings page
- `components/modules/settings/integration-card.tsx` — integration UI card
- `components/modules/settings/csv-import.tsx` — CSV upload + mapping UI
- Contact query functions in `lib/contacts/queries.ts`
- Task CRUD functions in `lib/tasks/actions.ts` + `lib/tasks/queries.ts`
- Task hooks in `hooks/use-tasks.ts`
- Contact hooks in `hooks/use-contacts.ts`
- Wire ElevenLabs client tools to `/api/jarvis/chat`

---

## 11. Success Criteria

1. Agent says "Create a deal for John Doe at 6724 Cabana Del Sol for 390k" → Jarvis asks "Buyer or seller?" → Agent says "Buyer" → Deal appears in `/deals` with milestones, Jarvis confirms via voice
2. Agent says "What needs my attention today?" → Jarvis reads the top 3 insights
3. Agent says "Text the Garcias that the appraisal came back fine" → If Twilio connected: text sends. If not: task created with the message content.
4. Agent says "Add ABC Mortgage as the lender on the Chen deal" → Stakeholder appears on deal detail
5. Agent says "What's on my to-do list?" → Jarvis reads back pending tasks
6. CSV contact import works end-to-end: upload → map columns → preview → import → contacts appear
7. Settings page shows all integration cards with connect/disconnect functionality
8. Every action that fails gracefully (missing integration) creates a task as fallback and tells the agent what to connect
