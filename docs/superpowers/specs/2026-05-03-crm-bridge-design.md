# CRM Bridge — Design Spec

**Date:** 2026-05-03
**Status:** Approved, plan to follow
**Owner:** Chato
**Strategy parent:** `2026-05-03-v1-strategy-and-rebrand.md`
**Blocks:** v1a launch — CRM bridge is the core differentiator

---

## 1. Purpose

ROI's v1 positioning is "the AI co-pilot that plugs into your CRM and runs your work autonomously." That story only works if the bridge to existing CRMs is real and reliable. This spec defines the bridge: how ROI mirrors data from external CRMs, how Roy's actions write back, and how the same code supports three CRMs through a clean adapter pattern.

The bridge ships in v1a with three adapters: Follow Up Boss, kvCORE, HubSpot. Adding more CRMs later (Salesforce, BoomTown, Sierra, Real Geeks, Chime/Lofty) is a single new adapter file each — no changes to Roy or the sync engine.

---

## 2. Architecture

```
┌─────────────────────────────────────────────────────────┐
│                       ROI APP                           │
│  ┌─────────┐  ┌─────────────┐  ┌────────────────────┐  │
│  │  Roy    │  │  CRM Bridge │  │  Custom Workflow   │  │
│  │ (voice) │  │   adapters  │  │      Engine        │  │
│  └────┬────┘  └──────┬──────┘  └─────────┬──────────┘  │
│       │              │                   │             │
│       └──────────────┴───────────────────┘             │
│                      │                                 │
│                ┌─────▼──────┐                          │
│                │  Postgres  │ ◄─ contacts, deals,      │
│                │ (Supabase) │    activities, tasks     │
│                └─────┬──────┘                          │
│                      │                                 │
│  ┌───────────────────▼────────────────────────────┐    │
│  │  Cron: every minute checks `next_poll_at`      │    │
│  │  Pulls deltas via adapter, write-back deltas    │    │
│  └────────────────────────────────────────────────┘    │
└────────────────────┬───────────────┬────────────────────┘
                     │               │
              ┌──────▼──────┐  ┌────▼──────┐  ┌──────────┐
              │     FUB     │  │  kvCORE   │  │ HubSpot  │
              │ (API key)   │  │ (OAuth)   │  │ (OAuth)  │
              └─────────────┘  └───────────┘  └──────────┘
```

**Data flow model:** Mirror sync. ROI maintains a local copy of contacts, deals, and activities. Roy reads from Postgres for speed. Writes happen to both ROI's tables AND the external CRM through the adapter.

**Sync trigger:** Polling cron, every minute, processing integrations whose `next_poll_at` has passed (default 15-min interval per integration). No webhooks in v1a — webhook support deferred to v1.5 when scale demands it.

**Workflow engine choice:** Custom inside ROI (not n8n). Roy is the brand; the workflow runtime that powers autonomous actions is native to our stack. n8n is reserved for internal ops only (signup emails, alerts).

---

## 3. Sync Scope

| Entity | Direction | Notes |
|---|---|---|
| **Contacts** | Bidirectional (read + write) | High-value sync. Roy creates and updates contacts in both ROI and the external CRM. |
| **Deals** | Read-only (external → ROI) | Each CRM models deals very differently. Pull them in for Roy to read context, but don't try to write back. Users manage deals in their source CRM for v1a. |
| **Activities (notes/calls/texts/emails)** | Write-only (ROI → external) | When Roy logs an interaction, push it to the external CRM as a note or activity record. We don't pull theirs. |
| **Tasks** | ROI-only | Too divergent across CRMs. Roy's task list is local. |

Deletes are not synced in v1a. If a contact is deleted in the source CRM, ROI's local copy stays (treated as historical). Users can re-link or manually delete in ROI Settings.

---

## 4. The CrmAdapter Interface

Single TypeScript contract every CRM implementation must satisfy.

```typescript
// lib/crm/adapter.ts

export interface CrmAdapter {
  readonly provider: "fub" | "kvcore" | "hubspot";
  readonly capabilities: AdapterCapabilities;

  // Auth
  authenticate(input: AuthInput): Promise<AuthResult>;
  refreshAuth?(creds: AuthCredentials): Promise<AuthCredentials>;

  // Read (incremental sync) — yields records as they arrive
  pullContacts(
    creds: AuthCredentials,
    cursor?: SyncCursor,
  ): AsyncIterable<ExternalContact>;
  pullDeals(
    creds: AuthCredentials,
    cursor?: SyncCursor,
  ): AsyncIterable<ExternalDeal>;

  // Write-back
  upsertContact(
    creds: AuthCredentials,
    contact: ContactPayload,
  ): Promise<{ externalId: string }>;
  logActivity(
    creds: AuthCredentials,
    externalContactId: string,
    activity: ActivityPayload,
  ): Promise<void>;
}

export interface AdapterCapabilities {
  hasOAuth: boolean;
  supportsCustomFields: boolean;
  supportsActivityLog: boolean;
  rateLimitPerMin: number;
  contactEntityName: string;     // "contact" | "person" | "lead"
  dealEntityName: string;        // "deal" | "opportunity" | "transaction"
}

export interface SyncCursor {
  raw: string;                                    // adapter-encoded cursor
  type: "page_token" | "timestamp" | "id_offset";
}

export interface ExternalContact {
  external_id: string;
  first_name: string;
  last_name?: string;
  email?: string;
  phone?: string;
  source?: string;                // CRM-reported lead source
  stage?: string;                 // CRM-reported pipeline stage
  external_updated_at: string;    // ISO timestamp from CRM, drives LWW
  raw: Record<string, unknown>;   // adapter-specific extras for future
}

export interface ExternalDeal {
  external_id: string;
  property_address?: string;
  contract_price?: number;
  status?: string;
  contact_external_id?: string;   // links back to contact
  external_updated_at: string;
  raw: Record<string, unknown>;
}

export interface ContactPayload {
  first_name: string;
  last_name?: string;
  email?: string;
  phone?: string;
  source?: string;
  stage?: string;
  notes?: string;
}

export interface ActivityPayload {
  type: "note" | "call" | "text" | "email" | "meeting";
  content: string;
  occurred_at: string;            // ISO timestamp
}
```

Adding a 4th CRM = create one new file (`lib/crm/adapters/<provider>-adapter.ts`) implementing the interface. No changes to Roy, sync engine, or schema.

---

## 5. Data Model Changes

### 5.1 Existing tables we keep using

- `integrations` — already has `provider`, `credentials`, `status`, `sync_health`, `config`. Used as-is.
- `sync_log` — already tracks runs by `direction`, `entity_type`, counts. Used as-is.
- `contacts.external_crm_id` and `external_crm_source` — already in `00001_foundation.sql`. Wired up.
- `contacts.last_contacted_at` — used by autonomous workflows.

### 5.2 New columns on existing tables

```sql
-- Migration 00009_crm_bridge.sql

alter table public.contacts
  add column external_synced_at timestamptz,
  add column external_updated_at timestamptz;

alter table public.deals
  add column external_crm_id text,
  add column external_crm_source text,
  add column external_synced_at timestamptz,
  add column external_updated_at timestamptz;

create index idx_contacts_external on public.contacts(external_crm_source, external_crm_id);
create index idx_deals_external on public.deals(external_crm_source, external_crm_id);
```

### 5.3 New table: `crm_sync_state`

```sql
create table public.crm_sync_state (
  id                  uuid primary key default uuid_generate_v4(),
  integration_id      uuid not null references public.integrations(id) on delete cascade,
  entity_type         text not null check (entity_type in ('contacts', 'deals')),
  last_cursor         text,
  cursor_type         text check (cursor_type in ('page_token', 'timestamp', 'id_offset')),
  last_full_sync_at   timestamptz,
  last_delta_sync_at  timestamptz,
  next_poll_at        timestamptz not null default now(),
  consecutive_errors  int not null default 0,
  unique(integration_id, entity_type)
);

create index idx_sync_state_due on public.crm_sync_state(next_poll_at)
  where consecutive_errors < 5;

alter table public.crm_sync_state enable row level security;
-- No user-facing read; service role only.
```

### 5.4 Add `capabilities` column to integrations

```sql
alter table public.integrations
  add column capabilities jsonb default '{}';
```

Capabilities snapshot is written at connect time so we don't re-query the adapter on every Roy session.

---

## 6. Auth Flows

| CRM | Method | UX | Stored credentials |
|---|---|---|---|
| **FUB** | Personal API key | Settings → Integrations → "Connect Follow Up Boss" → form with API key field | `{ "api_key": "..." }` |
| **kvCORE** | OAuth 2.0 (Inside Real Estate) | "Connect kvCORE" button → IRE OAuth screen → callback to `/api/integrations/kvcore/callback` | `{ "access_token", "refresh_token", "expires_at" }` |
| **HubSpot** | OAuth 2.0 | "Connect HubSpot" button → HubSpot OAuth screen → callback to `/api/integrations/hubspot/callback` | `{ "access_token", "refresh_token", "expires_at", "portal_id" }` |

All credentials stored encrypted in `integrations.credentials` (Supabase Vault for production).

### 6.1 Refresh token logic

Adapter calls are wrapped:

```
async function callWithRefresh(adapter, integration, fn) {
  try {
    return await fn(integration.credentials);
  } catch (err) {
    if (err.status !== 401 || !adapter.refreshAuth) throw err;
    const refreshed = await adapter.refreshAuth(integration.credentials);
    await supabase.from("integrations")
      .update({ credentials: refreshed })
      .eq("id", integration.id);
    return await fn(refreshed);  // retry once
  }
}
```

Used by both sync cron and Roy's write-back actions.

### 6.2 OAuth callback routes

Two new routes:
- `/api/integrations/kvcore/callback` — handles kvCORE OAuth code exchange
- `/api/integrations/hubspot/callback` — handles HubSpot OAuth code exchange

Each: validates state param, exchanges code for tokens, upserts into `integrations`, fetches initial capabilities via adapter, redirects user to `/settings/integrations?connected=<provider>`.

---

## 7. Sync Engine

### 7.1 Cron schedule

```json
// vercel.json
{
  "crons": [
    { "path": "/api/cron/crm-sync", "schedule": "* * * * *" }
  ]
}
```

Every minute. Vercel function with `maxDuration = 60`.

### 7.2 Cron logic

```
GET /api/cron/crm-sync (auth: Bearer CRON_SECRET)

1. SELECT s.*, i.* FROM crm_sync_state s
   JOIN integrations i ON i.id = s.integration_id
   WHERE s.next_poll_at <= now()
     AND s.consecutive_errors < 5
     AND i.status = 'connected'
   ORDER BY s.next_poll_at ASC
   LIMIT 50;

2. For each due (state, integration):
   a. const adapter = getAdapter(integration.provider)
   b. Refresh auth if needed (wrapper from 6.1)
   c. Iterate adapter.pullContacts(creds, parseCursor(last_cursor))
        for each ExternalContact:
          await upsertContact(state.integration_id, contact)  // see §8
   d. Update sync_state:
        last_cursor = encodeCursor(latest position)
        last_delta_sync_at = now()
        next_poll_at = now() + 15 minutes
        consecutive_errors = 0
   e. Insert sync_log row (direction='inbound', records_processed=N)

3. On error in any step:
   a. Increment consecutive_errors
   b. next_poll_at = now() + (2 ^ consecutive_errors) * 5 minutes
        // 5min, 10min, 20min, 40min, 80min back-off
   c. At 5 errors: log to error monitoring, set integrations.status='error'
   d. Insert sync_log row with error_details
```

### 7.3 First-time sync (full backfill)

When a user first connects a CRM:
- Insert `crm_sync_state` row with `next_poll_at = now()` (immediate).
- First cron tick picks it up, runs adapter.pullContacts with no cursor → full backfill.
- After backfill: set `last_full_sync_at = now()`, regular delta cycle begins.

For very large accounts (>10k contacts) the backfill spans multiple cron ticks; we just keep advancing the cursor until exhausted.

### 7.4 Write-back path (separate from cron)

When Roy creates/updates a contact:
1. Insert/update local `contacts` row.
2. Lookup org's primary `integrations` (provider with `type='crm'`, `status='connected'`).
3. Call `adapter.upsertContact(creds, payload)`.
4. Update local row's `external_crm_id` with returned id.
5. Insert `sync_log` row (`direction='outbound'`).

If write-back fails:
- Log to `sync_log` with `direction='outbound'` and error details.
- Don't roll back local insert (Roy's UX must continue).
- Set `contacts.external_synced_at = null` to mark the row as needing write-back retry.
- The 15-min sync cron picks up `where external_synced_at is null and external_crm_id is null` and retries write-back during its run.

For v1a, this is **best-effort write-back with passive retry via the regular sync cron**, plus a manual "Retry sync" button in Settings → Integrations. A dedicated retry queue with exponential backoff can be added in v1.5 if write-back failures become common.

---

## 8. Conflict Resolution: Last-Write-Wins by Timestamp

```
function upsertContact(integrationId, external):
  local = SELECT * FROM contacts
    WHERE external_crm_source = integration.provider
      AND external_crm_id = external.external_id

  if not local:
    INSERT new contact with external_synced_at = now,
                              external_updated_at = external.external_updated_at
    return

  external_ts = external.external_updated_at
  local_ts    = local.updated_at

  if external_ts > local_ts:
    UPDATE local with external's fields
    SET external_synced_at = now,
        external_updated_at = external_ts
  else:
    // local is newer; do nothing — write-back path handles pushing it
    SET external_synced_at = now  (touch only)
```

Edge cases:
- **First-ever import:** No local row → insert. external_synced_at = now.
- **Local was deleted:** Not synced in v1a. User must manually re-link or accept duplicate.
- **External was deleted:** v1a does not handle. HubSpot's tombstone API is deferred to v1.5.

This avoids overwriting Roy's autonomous edits with stale CRM data, AND avoids overwriting the agent's manual CRM edits with stale Roy data.

---

## 9. Capability Flags Drive Roy's Behavior

When a Roy session starts, Roy's system prompt is dynamically augmented based on the user's connected CRM:

```typescript
// lib/roi/prompts.ts (after rebrand from lib/jarvis/)

export async function buildRoyPrompt(userId: string): Promise<string> {
  const integration = await getActiveCrmIntegration(userId);
  const caps = integration?.capabilities ?? null;

  return `${BASE_ROY_PROMPT}

USER CONTEXT:
${integration ? `- CRM: ${integration.provider}` : "- No CRM connected"}
${caps ? `- Their CRM uses "${caps.contactEntityName}" for contacts and "${caps.dealEntityName}" for deals — use these words when speaking.` : ""}
${caps?.supportsActivityLog ? "- You can log activities to their CRM." : "- You CANNOT log activities to their CRM (only locally)."}
${caps?.supportsCustomFields ? "- Their CRM supports custom fields." : ""}
`;
}
```

Result:
- HubSpot user hears Roy say "I'll add this deal to your pipeline."
- kvCORE user hears Roy say "I'll add this opportunity to your pipeline."
- FUB user hears Roy say "I'll add this transaction to your pipeline."

Roy speaks the user's CRM dialect because the adapter declares it.

---

## 10. Per-CRM Adapter Specifics

### 10.1 FUB Adapter (`lib/crm/adapters/fub-adapter.ts`)
- **Auth:** API key. Header: `Authorization: Basic ${base64(api_key + ":")}`.
- **Endpoints used:** `GET /v1/people` (contacts), `POST /v1/events` (activities), `GET /v1/deals` (deals informational only).
- **Rate limit:** 60 req/min.
- **Cursor:** `lastUpdatedAfter` ISO timestamp.
- **Capabilities:**
  ```json
  {
    "hasOAuth": false,
    "supportsCustomFields": true,
    "supportsActivityLog": true,
    "contactEntityName": "person",
    "dealEntityName": "transaction",
    "rateLimitPerMin": 60
  }
  ```

### 10.2 kvCORE Adapter (`lib/crm/adapters/kvcore-adapter.ts`)
- **Auth:** OAuth 2.0 via Inside Real Estate. Refresh token lasts 90 days.
- **Endpoints used:** `GET /v1.0/Leads`, `POST /v1.0/Notes`, `GET /v1.0/Opportunities`.
- **Rate limit:** ~120 req/min (documented as "reasonable use").
- **Cursor:** Date-based `updatedAfter` query param.
- **Capabilities:**
  ```json
  {
    "hasOAuth": true,
    "supportsCustomFields": false,
    "supportsActivityLog": true,
    "contactEntityName": "lead",
    "dealEntityName": "opportunity",
    "rateLimitPerMin": 120
  }
  ```

### 10.3 HubSpot Adapter (`lib/crm/adapters/hubspot-adapter.ts`)
- **Auth:** OAuth 2.0. Refresh token lasts 6 months.
- **Endpoints used:** `GET /crm/v3/objects/contacts`, `GET /crm/v3/objects/deals`, `POST /crm/v3/objects/notes`. Companies/tickets/etc. deferred.
- **Rate limit:** 100 req/10sec (≈600/min).
- **Cursor:** Page tokens (`after` parameter on the API).
- **Capabilities:**
  ```json
  {
    "hasOAuth": true,
    "supportsCustomFields": true,
    "supportsActivityLog": true,
    "contactEntityName": "contact",
    "dealEntityName": "deal",
    "rateLimitPerMin": 600
  }
  ```

---

## 11. UI Surfaces

Two new pages:

### 11.1 Settings → Integrations

- List of available CRMs (FUB, kvCORE, HubSpot) with connect buttons.
- Connected integration shows: provider name, status, last sync time, contact count, "Disconnect" + "Refresh now" buttons.
- FUB: shows "Add API key" form.
- kvCORE / HubSpot: shows "Connect" button that initiates OAuth.

### 11.2 Sync status indicator

In the app shell, a small badge near the user avatar:
- Green dot: synced within last 30 min.
- Yellow: 30-60 min stale.
- Red with tooltip: error state, click to view sync log.

Click → modal showing recent `sync_log` entries with timestamps, counts, errors.

---

## 12. Error Handling Matrix

| Failure | Response |
|---|---|
| User enters bad FUB API key | Validation request fails → show "Invalid API key" inline. Don't save integration row. |
| OAuth callback receives error param | Redirect to `/settings/integrations?error=<reason>`. Show user-friendly message. |
| Refresh token expired | Mark `integrations.status = 'error'`, surface in UI as "Reconnect kvCORE". User clicks button to redo OAuth. |
| External CRM API returns 5xx | Increment consecutive_errors, exponential backoff, log to sync_log. |
| Rate limit (429) hit | Treat as 5xx for backoff purposes. Use Retry-After header if present. |
| Adapter throws unhandled error | Catch in cron handler, log to sync_log + Sentry, increment errors, advance cursor only on success. |
| Write-back fails after Roy action | Log error, mark contact for retry, don't fail Roy's UX. |
| User has 2 CRMs connected (rare) | UI prevents in v1a — only one CRM integration allowed per org. Switching requires disconnect first. |
| User disconnects CRM with active sync | Cancel cron processing for that integration. Contacts stay (treated as orphans, can be re-linked). |

---

## 13. Security

- Credentials encrypted at rest via Supabase Vault.
- All adapter calls server-side only (`"use server"` or API routes).
- OAuth state parameters used to prevent CSRF on callback routes.
- Webhook signature verification (when added in v1.5).
- API keys never logged. Mask in error_detail strings (replace with `***`).
- Service role required for cron + sync state writes; users can read their own sync_log only.

---

## 14. Out of Scope (deferred)

- **Webhooks** — defers to v1.5 when scale demands it. Polling sufficient for v1a.
- **Delete sync** — local deletes don't push, external deletes don't pull. Defer to v1.5.
- **Tombstones** — HubSpot supports them, but we don't process them in v1a.
- **Full deal write-back** — v1a is read-only for deals. Bidirectional deal sync defers to v2.0.
- **Activities pull (read theirs)** — write-only in v1a. Pulling activities defers to v1.5.
- **Multiple CRMs per org** — UI prevents it. Defers indefinitely (rare use case).
- **Salesforce, BoomTown, Sierra Interactive, Real Geeks, Chime/Lofty adapters** — v2.x. Adapter pattern means each is a single file when we get there.
- **Visual workflow builder** — engine ships in v1a; UI defers to v2.0.
- **Field mapping UI** — for v1a, mapping is hard-coded in the adapter. Users can't customize. Defers to v2.0+.

---

## 15. Success Criteria

V1a CRM bridge ships successfully if:

- Each adapter passes a contract test suite (~15 tests per adapter): authenticate, full backfill, incremental delta, write-back, refresh token.
- Average sync lag stays under 16 minutes (15-min interval + 1 min cron = max 16).
- Sync error rate < 1% per integration after the first day.
- Round-trip integrity: a contact created in ROI appears in external CRM within 30 sec, and changes from external CRM appear in ROI within 16 min.
- Capability flags correctly drive Roy's language for all three CRMs in user testing.
- 50+ paying users have connected at least one CRM in the first 30 days.

---

## 16. Implementation Order (Preview for the Plan)

1. Schema migration `00009_crm_bridge.sql` — new columns + `crm_sync_state` + capabilities.
2. `CrmAdapter` interface + types in `lib/crm/`.
3. Generic `callWithRefresh` wrapper + auth helpers.
4. FUB adapter (simplest — API key, no OAuth).
5. Sync engine cron (`/api/cron/crm-sync`) — with FUB only, end-to-end working.
6. Write-back path integrated into existing contact handlers.
7. kvCORE adapter + OAuth callback route.
8. HubSpot adapter + OAuth callback route.
9. Settings → Integrations UI page.
10. Sync status badge in app shell.
11. Error monitoring + sync_log UI (read-only viewer in Settings).
12. Capability-flag injection into Roy's system prompt.
13. End-to-end test: connect each CRM in test mode, verify round-trip.
