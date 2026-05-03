# CRM Bridge Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a CRM bridge that mirrors data between ROI and three external CRMs (Follow Up Boss, kvCORE, HubSpot) through a shared adapter interface, with 15-minute polling sync, last-write-wins conflict resolution, and capability flags that drive Roy's voice persona.

**Architecture:** Mirror sync (cache locally, write back to external). Each CRM has one adapter file implementing the shared `CrmAdapter` interface. A single cron job (`/api/cron/crm-sync`) runs every minute and processes integrations whose `next_poll_at` has passed. Write-back happens inline when Roy takes actions. Capability flags from each adapter dynamically augment Roy's system prompt so the voice speaks each CRM's dialect.

**Tech Stack:** Next.js 16 App Router, TypeScript, Supabase (Postgres + RLS), vitest, Vercel cron, Stripe-style adapter pattern.

**Spec:** `docs/superpowers/specs/2026-05-03-crm-bridge-design.md`

**Pre-flight checks (read before any task):**
- Next.js 16 has breaking changes vs training data. Before writing any route handler or middleware, check `roi-plus/node_modules/next/dist/docs/` for the relevant feature.
- Three OAuth apps must be registered in dev environments before Tasks 8-9 can be tested end-to-end:
  - **kvCORE / Inside Real Estate** developer portal — get client_id, client_secret
  - **HubSpot** developer account — get client_id, client_secret, set redirect URI to `https://<app-url>/api/integrations/hubspot/callback`
  - **FUB** — agents get personal API keys directly from their FUB account; no OAuth registration needed
- Add to `roi-plus/.env.local` and Vercel:
  ```
  KVCORE_CLIENT_ID=...
  KVCORE_CLIENT_SECRET=...
  KVCORE_REDIRECT_URI=https://<app-url>/api/integrations/kvcore/callback
  HUBSPOT_CLIENT_ID=...
  HUBSPOT_CLIENT_SECRET=...
  HUBSPOT_REDIRECT_URI=https://<app-url>/api/integrations/hubspot/callback
  CRON_SECRET=<openssl rand -hex 32>
  ```

---

## Task 0: Test Framework Setup (skip if already installed)

**Files:**
- Modify: `roi-plus/package.json`
- Create: `roi-plus/vitest.config.ts`
- Create: `roi-plus/tests/setup.ts`

- [ ] **Step 1: Check if vitest is already installed**

Run from `roi-plus/`:
```bash
test -f vitest.config.ts && echo "exists, skip Task 0" || echo "not installed, continue"
```

If exists, skip to Task 1. Otherwise:

- [ ] **Step 2: Install vitest + testing-library**

```bash
npm install -D vitest@^2 @vitest/ui @testing-library/react @testing-library/jest-dom jsdom @vitejs/plugin-react
```

- [ ] **Step 3: Add scripts**

In `roi-plus/package.json` under `scripts`:
```json
"test": "vitest run",
"test:watch": "vitest",
"test:ui": "vitest --ui"
```

- [ ] **Step 4: Create vitest.config.ts**

Create `roi-plus/vitest.config.ts`:
```typescript
import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import path from "node:path";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./tests/setup.ts"],
    include: ["tests/**/*.test.{ts,tsx}"],
  },
  resolve: {
    alias: { "@": path.resolve(__dirname, "./") },
  },
});
```

- [ ] **Step 5: Create tests/setup.ts**

Create `roi-plus/tests/setup.ts`:
```typescript
import "@testing-library/jest-dom/vitest";
import { vi } from "vitest";
vi.mock("server-only", () => ({}));
```

- [ ] **Step 6: Verify**

```bash
npx vitest run --reporter=verbose
```
Expected: exits 0 with "No test files found".

- [ ] **Step 7: Commit**

```bash
git add roi-plus/package.json roi-plus/package-lock.json roi-plus/vitest.config.ts roi-plus/tests/setup.ts
git commit -m "test: add vitest setup for CRM bridge tests"
```

---

## Task 1: Database Migration

**Files:**
- Create: `roi-plus/supabase/migrations/00009_crm_bridge.sql`

- [ ] **Step 1: Write the migration**

Create `roi-plus/supabase/migrations/00009_crm_bridge.sql`:
```sql
-- ============================================================
-- MIGRATION 00009 — CRM Bridge
-- Adds external sync columns, sync state tracking,
-- and capability flags on integrations.
-- ============================================================

-- ------------------------------------------------------------
-- Add external sync columns to contacts
-- ------------------------------------------------------------
alter table public.contacts
  add column external_synced_at timestamptz,
  add column external_updated_at timestamptz;

-- ------------------------------------------------------------
-- Add external sync columns to deals
-- ------------------------------------------------------------
alter table public.deals
  add column external_crm_id text,
  add column external_crm_source text,
  add column external_synced_at timestamptz,
  add column external_updated_at timestamptz;

create index idx_contacts_external on public.contacts(external_crm_source, external_crm_id);
create index idx_deals_external on public.deals(external_crm_source, external_crm_id);

-- ------------------------------------------------------------
-- Sync state tracking per integration + entity
-- ------------------------------------------------------------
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

create index idx_sync_state_due
  on public.crm_sync_state(next_poll_at)
  where consecutive_errors < 5;

-- ------------------------------------------------------------
-- Capabilities snapshot on integrations (for Roy prompt)
-- ------------------------------------------------------------
alter table public.integrations
  add column capabilities jsonb default '{}';

-- ------------------------------------------------------------
-- RLS — service role only for sync state
-- ------------------------------------------------------------
alter table public.crm_sync_state enable row level security;
-- No SELECT policy: only service role reads/writes.
```

- [ ] **Step 2: Apply migration locally**

```bash
cd roi-plus && npx supabase db reset
```
Expected: all migrations through 00009 run cleanly.

- [ ] **Step 3: Verify schema**

```bash
npx supabase db diff
```
Expected: no schema drift.

- [ ] **Step 4: Commit**

```bash
git add roi-plus/supabase/migrations/00009_crm_bridge.sql
git commit -m "feat(db): add CRM bridge schema (sync state, external columns, capabilities)"
```

---

## Task 2: CrmAdapter Interface and Shared Types

**Files:**
- Create: `roi-plus/lib/crm/adapter.ts`

- [ ] **Step 1: Create the interface file**

Create `roi-plus/lib/crm/adapter.ts`:
```typescript
// Shared contract every CRM adapter implements.

export type CrmProvider = "fub" | "kvcore" | "hubspot";

export interface AdapterCapabilities {
  hasOAuth: boolean;
  supportsCustomFields: boolean;
  supportsActivityLog: boolean;
  rateLimitPerMin: number;
  contactEntityName: string;     // "contact" | "person" | "lead"
  dealEntityName: string;        // "deal" | "opportunity" | "transaction"
}

export interface AuthCredentials {
  // FUB
  api_key?: string;
  // OAuth (kvCORE, HubSpot)
  access_token?: string;
  refresh_token?: string;
  expires_at?: string;           // ISO timestamp
  // HubSpot only
  portal_id?: string;
}

export interface AuthInput {
  // For API-key adapters: { api_key: "..." }
  // For OAuth adapters: { code: "...", redirect_uri: "..." }
  [key: string]: string | undefined;
}

export interface AuthResult {
  credentials: AuthCredentials;
  capabilities: AdapterCapabilities;
}

export interface SyncCursor {
  raw: string;
  type: "page_token" | "timestamp" | "id_offset";
}

export interface ExternalContact {
  external_id: string;
  first_name: string;
  last_name?: string;
  email?: string;
  phone?: string;
  source?: string;
  stage?: string;
  external_updated_at: string;   // ISO
  raw: Record<string, unknown>;
}

export interface ExternalDeal {
  external_id: string;
  property_address?: string;
  contract_price?: number;
  status?: string;
  contact_external_id?: string;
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
  occurred_at: string;
}

export interface CrmAdapter {
  readonly provider: CrmProvider;
  readonly capabilities: AdapterCapabilities;

  authenticate(input: AuthInput): Promise<AuthResult>;
  refreshAuth?(creds: AuthCredentials): Promise<AuthCredentials>;

  pullContacts(
    creds: AuthCredentials,
    cursor?: SyncCursor,
  ): AsyncIterable<ExternalContact>;
  pullDeals(
    creds: AuthCredentials,
    cursor?: SyncCursor,
  ): AsyncIterable<ExternalDeal>;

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
```

- [ ] **Step 2: Verify it type-checks**

```bash
cd roi-plus && npx tsc --noEmit
```
Expected: no errors.

- [ ] **Step 3: Commit**

```bash
git add roi-plus/lib/crm/adapter.ts
git commit -m "feat(crm): add shared CrmAdapter interface and types"
```

---

## Task 3: Auth Wrapper Helper (TDD)

**Files:**
- Create: `roi-plus/lib/crm/auth-wrapper.ts`
- Create: `roi-plus/tests/lib/crm/auth-wrapper.test.ts`

- [ ] **Step 1: Write failing tests**

Create `roi-plus/tests/lib/crm/auth-wrapper.test.ts`:
```typescript
import { describe, it, expect, vi } from "vitest";
import { callWithRefresh } from "@/lib/crm/auth-wrapper";
import type { CrmAdapter, AuthCredentials } from "@/lib/crm/adapter";

const mockCreds: AuthCredentials = { access_token: "old", refresh_token: "rt" };
const refreshedCreds: AuthCredentials = { access_token: "new", refresh_token: "rt" };

const buildAdapter = (refreshFn = vi.fn(async () => refreshedCreds)): CrmAdapter =>
  ({
    provider: "hubspot",
    capabilities: {} as never,
    authenticate: vi.fn(),
    refreshAuth: refreshFn,
  }) as never;

describe("callWithRefresh", () => {
  it("returns result on success without refresh", async () => {
    const adapter = buildAdapter();
    const fn = vi.fn(async () => "ok");
    const persistFn = vi.fn();

    const result = await callWithRefresh(adapter, mockCreds, fn, persistFn);

    expect(result).toBe("ok");
    expect(fn).toHaveBeenCalledOnce();
    expect(adapter.refreshAuth).not.toHaveBeenCalled();
    expect(persistFn).not.toHaveBeenCalled();
  });

  it("refreshes and retries on 401", async () => {
    const adapter = buildAdapter();
    const persistFn = vi.fn();
    const fn = vi
      .fn()
      .mockRejectedValueOnce(Object.assign(new Error("unauth"), { status: 401 }))
      .mockResolvedValueOnce("ok-after-refresh");

    const result = await callWithRefresh(adapter, mockCreds, fn, persistFn);

    expect(result).toBe("ok-after-refresh");
    expect(adapter.refreshAuth).toHaveBeenCalledOnce();
    expect(persistFn).toHaveBeenCalledWith(refreshedCreds);
    expect(fn).toHaveBeenCalledTimes(2);
  });

  it("does not retry if adapter has no refreshAuth", async () => {
    const adapter = { ...buildAdapter(), refreshAuth: undefined } as CrmAdapter;
    const fn = vi.fn().mockRejectedValue(Object.assign(new Error("unauth"), { status: 401 }));

    await expect(
      callWithRefresh(adapter, mockCreds, fn, vi.fn()),
    ).rejects.toThrow("unauth");
    expect(fn).toHaveBeenCalledOnce();
  });

  it("does not retry on non-401 errors", async () => {
    const adapter = buildAdapter();
    const fn = vi.fn().mockRejectedValue(Object.assign(new Error("server"), { status: 500 }));

    await expect(
      callWithRefresh(adapter, mockCreds, fn, vi.fn()),
    ).rejects.toThrow("server");
    expect(adapter.refreshAuth).not.toHaveBeenCalled();
  });
});
```

- [ ] **Step 2: Run to verify it fails**

```bash
npx vitest run tests/lib/crm/auth-wrapper.test.ts
```
Expected: FAIL — module not found.

- [ ] **Step 3: Implement the wrapper**

Create `roi-plus/lib/crm/auth-wrapper.ts`:
```typescript
import "server-only";
import type { CrmAdapter, AuthCredentials } from "./adapter";

/**
 * Wraps a single adapter call with automatic 401 retry.
 * On 401, calls adapter.refreshAuth(), persists new creds via persistFn,
 * then retries the operation once with refreshed creds.
 */
export async function callWithRefresh<T>(
  adapter: CrmAdapter,
  creds: AuthCredentials,
  fn: (creds: AuthCredentials) => Promise<T>,
  persistFn: (creds: AuthCredentials) => Promise<void> | void,
): Promise<T> {
  try {
    return await fn(creds);
  } catch (err) {
    const status = (err as { status?: number }).status;
    if (status !== 401 || !adapter.refreshAuth) throw err;

    const refreshed = await adapter.refreshAuth(creds);
    await persistFn(refreshed);
    return await fn(refreshed);
  }
}
```

- [ ] **Step 4: Run tests**

```bash
npx vitest run tests/lib/crm/auth-wrapper.test.ts
```
Expected: 4 PASS.

- [ ] **Step 5: Commit**

```bash
git add roi-plus/lib/crm/auth-wrapper.ts roi-plus/tests/lib/crm/auth-wrapper.test.ts
git commit -m "feat(crm): add callWithRefresh auth wrapper with tests"
```

---

## Task 4: FUB Adapter (TDD)

**Files:**
- Create: `roi-plus/lib/crm/adapters/fub-adapter.ts`
- Create: `roi-plus/tests/lib/crm/fub-adapter.test.ts`

- [ ] **Step 1: Write failing tests**

Create `roi-plus/tests/lib/crm/fub-adapter.test.ts`:
```typescript
import { describe, it, expect, beforeEach, vi } from "vitest";
import { fubAdapter } from "@/lib/crm/adapters/fub-adapter";

const mockFetch = vi.fn();
beforeEach(() => {
  mockFetch.mockReset();
  vi.stubGlobal("fetch", mockFetch);
});

describe("fubAdapter", () => {
  it("declares correct provider and capabilities", () => {
    expect(fubAdapter.provider).toBe("fub");
    expect(fubAdapter.capabilities.hasOAuth).toBe(false);
    expect(fubAdapter.capabilities.contactEntityName).toBe("person");
    expect(fubAdapter.capabilities.dealEntityName).toBe("transaction");
    expect(fubAdapter.capabilities.rateLimitPerMin).toBe(60);
  });

  it("authenticates with API key by hitting /v1/identity", async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => ({ user: { id: 1, name: "Test" } }),
    });

    const result = await fubAdapter.authenticate({ api_key: "test_key" });

    expect(result.credentials.api_key).toBe("test_key");
    expect(result.capabilities).toBe(fubAdapter.capabilities);
    expect(mockFetch).toHaveBeenCalledWith(
      "https://api.followupboss.com/v1/identity",
      expect.objectContaining({
        headers: expect.objectContaining({
          Authorization: `Basic ${Buffer.from("test_key:").toString("base64")}`,
        }),
      }),
    );
  });

  it("rejects authentication on 401 from FUB", async () => {
    mockFetch.mockResolvedValueOnce({ ok: false, status: 401, json: async () => ({}) });

    await expect(
      fubAdapter.authenticate({ api_key: "bad_key" }),
    ).rejects.toThrow();
  });

  it("pullContacts yields contacts with mapped fields", async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => ({
        people: [
          {
            id: 42,
            firstName: "Alice",
            lastName: "Smith",
            emails: [{ value: "a@b.com" }],
            phones: [{ value: "555-1234" }],
            stage: "Hot",
            source: "Zillow",
            updated: "2026-04-01T12:00:00Z",
          },
        ],
        _metadata: { next: null },
      }),
    });

    const out: unknown[] = [];
    for await (const c of fubAdapter.pullContacts(
      { api_key: "k" },
      undefined,
    )) {
      out.push(c);
    }

    expect(out).toHaveLength(1);
    expect(out[0]).toMatchObject({
      external_id: "42",
      first_name: "Alice",
      last_name: "Smith",
      email: "a@b.com",
      phone: "555-1234",
      stage: "Hot",
      source: "Zillow",
      external_updated_at: "2026-04-01T12:00:00Z",
    });
  });

  it("upsertContact POSTs to /v1/people and returns external id", async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => ({ id: 99 }),
    });

    const result = await fubAdapter.upsertContact(
      { api_key: "k" },
      {
        first_name: "Bob",
        last_name: "Jones",
        email: "b@c.com",
        phone: "555-2222",
      },
    );

    expect(result).toEqual({ externalId: "99" });
    expect(mockFetch).toHaveBeenCalledWith(
      "https://api.followupboss.com/v1/people",
      expect.objectContaining({
        method: "POST",
        body: expect.any(String),
      }),
    );
    const body = JSON.parse((mockFetch.mock.calls[0][1] as { body: string }).body);
    expect(body.firstName).toBe("Bob");
    expect(body.emails).toEqual([{ value: "b@c.com" }]);
  });

  it("logActivity POSTs a note event", async () => {
    mockFetch.mockResolvedValueOnce({ ok: true, status: 200, json: async () => ({}) });

    await fubAdapter.logActivity({ api_key: "k" }, "42", {
      type: "note",
      content: "Talked about price",
      occurred_at: "2026-04-15T10:00:00Z",
    });

    expect(mockFetch).toHaveBeenCalledWith(
      "https://api.followupboss.com/v1/notes",
      expect.objectContaining({ method: "POST" }),
    );
  });
});
```

- [ ] **Step 2: Run to verify failure**

```bash
npx vitest run tests/lib/crm/fub-adapter.test.ts
```
Expected: FAIL.

- [ ] **Step 3: Implement the adapter**

Create `roi-plus/lib/crm/adapters/fub-adapter.ts`:
```typescript
import "server-only";
import type {
  CrmAdapter,
  AuthCredentials,
  AuthInput,
  AuthResult,
  AdapterCapabilities,
  ContactPayload,
  ActivityPayload,
  ExternalContact,
  ExternalDeal,
  SyncCursor,
} from "../adapter";

const BASE = "https://api.followupboss.com";

const FUB_CAPS: AdapterCapabilities = {
  hasOAuth: false,
  supportsCustomFields: true,
  supportsActivityLog: true,
  rateLimitPerMin: 60,
  contactEntityName: "person",
  dealEntityName: "transaction",
};

function authHeader(apiKey: string): string {
  return `Basic ${Buffer.from(`${apiKey}:`).toString("base64")}`;
}

async function fubFetch(
  apiKey: string,
  path: string,
  init?: RequestInit,
): Promise<unknown> {
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: {
      Authorization: authHeader(apiKey),
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    const err = new Error(`FUB ${res.status} ${path}`) as Error & { status: number };
    err.status = res.status;
    throw err;
  }
  return res.json();
}

interface FubPerson {
  id: number;
  firstName?: string;
  lastName?: string;
  emails?: { value: string }[];
  phones?: { value: string }[];
  stage?: string;
  source?: string;
  updated?: string;
}

function mapPerson(p: FubPerson): ExternalContact {
  return {
    external_id: String(p.id),
    first_name: p.firstName ?? "",
    last_name: p.lastName,
    email: p.emails?.[0]?.value,
    phone: p.phones?.[0]?.value,
    stage: p.stage,
    source: p.source,
    external_updated_at: p.updated ?? new Date().toISOString(),
    raw: p as Record<string, unknown>,
  };
}

async function* pullContactsImpl(
  creds: AuthCredentials,
  cursor?: SyncCursor,
): AsyncIterable<ExternalContact> {
  if (!creds.api_key) throw new Error("FUB: missing api_key");
  let path = "/v1/people?limit=100";
  if (cursor?.type === "timestamp") {
    path += `&lastUpdatedAfter=${encodeURIComponent(cursor.raw)}`;
  }

  while (path) {
    const data = (await fubFetch(creds.api_key, path)) as {
      people?: FubPerson[];
      _metadata?: { next?: string | null };
    };
    for (const p of data.people ?? []) yield mapPerson(p);
    path = data._metadata?.next ? data._metadata.next.replace(BASE, "") : "";
  }
}

async function* pullDealsImpl(
  creds: AuthCredentials,
  cursor?: SyncCursor,
): AsyncIterable<ExternalDeal> {
  if (!creds.api_key) throw new Error("FUB: missing api_key");
  let path = "/v1/deals?limit=100";
  if (cursor?.type === "timestamp") {
    path += `&lastUpdatedAfter=${encodeURIComponent(cursor.raw)}`;
  }
  while (path) {
    const data = (await fubFetch(creds.api_key, path)) as {
      deals?: Array<{
        id: number;
        propertyAddress?: string;
        price?: number;
        status?: string;
        personId?: number;
        updated?: string;
      }>;
      _metadata?: { next?: string | null };
    };
    for (const d of data.deals ?? []) {
      yield {
        external_id: String(d.id),
        property_address: d.propertyAddress,
        contract_price: d.price,
        status: d.status,
        contact_external_id: d.personId ? String(d.personId) : undefined,
        external_updated_at: d.updated ?? new Date().toISOString(),
        raw: d as Record<string, unknown>,
      };
    }
    path = data._metadata?.next ? data._metadata.next.replace(BASE, "") : "";
  }
}

export const fubAdapter: CrmAdapter = {
  provider: "fub",
  capabilities: FUB_CAPS,

  async authenticate(input: AuthInput): Promise<AuthResult> {
    const apiKey = input.api_key;
    if (!apiKey) throw new Error("FUB: api_key required");
    await fubFetch(apiKey, "/v1/identity"); // throws on 401
    return {
      credentials: { api_key: apiKey },
      capabilities: FUB_CAPS,
    };
  },

  pullContacts: pullContactsImpl,
  pullDeals: pullDealsImpl,

  async upsertContact(
    creds: AuthCredentials,
    contact: ContactPayload,
  ): Promise<{ externalId: string }> {
    if (!creds.api_key) throw new Error("FUB: missing api_key");
    const body = {
      firstName: contact.first_name,
      lastName: contact.last_name,
      emails: contact.email ? [{ value: contact.email }] : [],
      phones: contact.phone ? [{ value: contact.phone }] : [],
      source: contact.source,
      stage: contact.stage,
    };
    const data = (await fubFetch(creds.api_key, "/v1/people", {
      method: "POST",
      body: JSON.stringify(body),
    })) as { id: number };
    return { externalId: String(data.id) };
  },

  async logActivity(
    creds: AuthCredentials,
    externalContactId: string,
    activity: ActivityPayload,
  ): Promise<void> {
    if (!creds.api_key) throw new Error("FUB: missing api_key");
    await fubFetch(creds.api_key, "/v1/notes", {
      method: "POST",
      body: JSON.stringify({
        personId: Number(externalContactId),
        body: activity.content,
        type: activity.type,
      }),
    });
  },
};
```

- [ ] **Step 4: Run tests**

```bash
npx vitest run tests/lib/crm/fub-adapter.test.ts
```
Expected: 6 PASS.

- [ ] **Step 5: Commit**

```bash
git add roi-plus/lib/crm/adapters/fub-adapter.ts roi-plus/tests/lib/crm/fub-adapter.test.ts
git commit -m "feat(crm): add Follow Up Boss adapter with TDD"
```

---

## Task 5: Adapter Registry

**Files:**
- Create: `roi-plus/lib/crm/registry.ts`

- [ ] **Step 1: Implement registry**

Create `roi-plus/lib/crm/registry.ts`:
```typescript
import "server-only";
import type { CrmAdapter, CrmProvider } from "./adapter";
import { fubAdapter } from "./adapters/fub-adapter";

const registry = new Map<CrmProvider, CrmAdapter>();
registry.set("fub", fubAdapter);
// kvCORE and HubSpot registered when those adapters land (Tasks 8-9)

export function getAdapter(provider: CrmProvider): CrmAdapter {
  const adapter = registry.get(provider);
  if (!adapter) throw new Error(`Unknown CRM provider: ${provider}`);
  return adapter;
}

export function listAdapters(): CrmAdapter[] {
  return Array.from(registry.values());
}
```

- [ ] **Step 2: Type-check**

```bash
cd roi-plus && npx tsc --noEmit
```
Expected: no errors.

- [ ] **Step 3: Commit**

```bash
git add roi-plus/lib/crm/registry.ts
git commit -m "feat(crm): add adapter registry with FUB registered"
```

---

## Task 6: LWW Upsert Helper (TDD)

**Files:**
- Create: `roi-plus/lib/crm/upsert.ts`
- Create: `roi-plus/tests/lib/crm/upsert.test.ts`

- [ ] **Step 1: Write failing tests for the pure function**

Create `roi-plus/tests/lib/crm/upsert.test.ts`:
```typescript
import { describe, it, expect } from "vitest";
import { resolveLWW } from "@/lib/crm/upsert";

describe("resolveLWW", () => {
  it("returns 'insert' when local is null", () => {
    expect(
      resolveLWW({
        local: null,
        externalUpdatedAt: "2026-04-15T10:00:00Z",
      }),
    ).toBe("insert");
  });

  it("returns 'update_local' when external is newer", () => {
    expect(
      resolveLWW({
        local: { updated_at: "2026-04-14T00:00:00Z" },
        externalUpdatedAt: "2026-04-15T10:00:00Z",
      }),
    ).toBe("update_local");
  });

  it("returns 'keep_local' when local is newer", () => {
    expect(
      resolveLWW({
        local: { updated_at: "2026-04-16T00:00:00Z" },
        externalUpdatedAt: "2026-04-15T10:00:00Z",
      }),
    ).toBe("keep_local");
  });

  it("returns 'keep_local' when timestamps equal (local already in sync)", () => {
    expect(
      resolveLWW({
        local: { updated_at: "2026-04-15T10:00:00Z" },
        externalUpdatedAt: "2026-04-15T10:00:00Z",
      }),
    ).toBe("keep_local");
  });
});
```

- [ ] **Step 2: Verify failure**

```bash
npx vitest run tests/lib/crm/upsert.test.ts
```
Expected: FAIL.

- [ ] **Step 3: Implement pure resolver + DB-touching upsert**

Create `roi-plus/lib/crm/upsert.ts`:
```typescript
import "server-only";
import { serviceClient } from "@/lib/supabase/service";
import type { ExternalContact, CrmProvider } from "./adapter";

export type LWWDecision = "insert" | "update_local" | "keep_local";

export interface LWWInput {
  local: { updated_at: string } | null;
  externalUpdatedAt: string;
}

export function resolveLWW(input: LWWInput): LWWDecision {
  if (!input.local) return "insert";
  if (input.externalUpdatedAt > input.local.updated_at) return "update_local";
  return "keep_local";
}

/**
 * Upserts a single external contact into the local contacts table
 * using LWW conflict resolution. Service role only.
 */
export async function upsertExternalContact(args: {
  organizationId: string;
  provider: CrmProvider;
  contact: ExternalContact;
}): Promise<void> {
  const supabase = serviceClient();

  const { data: local } = await supabase
    .from("contacts")
    .select("id, updated_at")
    .eq("organization_id", args.organizationId)
    .eq("external_crm_source", args.provider)
    .eq("external_crm_id", args.contact.external_id)
    .maybeSingle();

  const decision = resolveLWW({
    local: local ?? null,
    externalUpdatedAt: args.contact.external_updated_at,
  });

  if (decision === "keep_local") {
    if (local) {
      await supabase
        .from("contacts")
        .update({ external_synced_at: new Date().toISOString() })
        .eq("id", local.id);
    }
    return;
  }

  const payload = {
    organization_id: args.organizationId,
    first_name: args.contact.first_name,
    last_name: args.contact.last_name ?? null,
    email: args.contact.email ?? null,
    phone: args.contact.phone ?? null,
    source: args.contact.source ?? null,
    stage: args.contact.stage ?? "new",
    external_crm_source: args.provider,
    external_crm_id: args.contact.external_id,
    external_synced_at: new Date().toISOString(),
    external_updated_at: args.contact.external_updated_at,
  };

  if (decision === "insert") {
    await supabase.from("contacts").insert(payload as never);
  } else {
    await supabase.from("contacts").update(payload as never).eq("id", local!.id);
  }
}
```

- [ ] **Step 4: Run tests**

```bash
npx vitest run tests/lib/crm/upsert.test.ts
```
Expected: 4 PASS.

- [ ] **Step 5: Commit**

```bash
git add roi-plus/lib/crm/upsert.ts roi-plus/tests/lib/crm/upsert.test.ts
git commit -m "feat(crm): add last-write-wins upsert with pure resolver tests"
```

---

## Task 7: Sync Engine Cron

**Files:**
- Create: `roi-plus/app/api/cron/crm-sync/route.ts`
- Create: `roi-plus/lib/crm/sync-engine.ts`

- [ ] **Step 1: Implement sync engine core**

Create `roi-plus/lib/crm/sync-engine.ts`:
```typescript
import "server-only";
import { serviceClient } from "@/lib/supabase/service";
import { getAdapter } from "./registry";
import { callWithRefresh } from "./auth-wrapper";
import { upsertExternalContact } from "./upsert";
import type { CrmProvider, AuthCredentials, SyncCursor } from "./adapter";

interface DueIntegration {
  integration_id: string;
  organization_id: string;
  provider: CrmProvider;
  credentials: AuthCredentials;
  entity_type: "contacts" | "deals";
  last_cursor: string | null;
  cursor_type: "page_token" | "timestamp" | "id_offset" | null;
  consecutive_errors: number;
}

const POLL_INTERVAL_MIN = 15;
const MAX_BATCH = 50;
const MAX_BACKOFF_MIN = 80;

export async function runSyncCycle(): Promise<{
  processed: number;
  errors: number;
}> {
  const supabase = serviceClient();

  const { data: due } = await supabase
    .rpc("get_due_sync_states", { batch_size: MAX_BATCH })
    .returns<DueIntegration[]>();

  if (!due || due.length === 0) return { processed: 0, errors: 0 };

  let processed = 0;
  let errors = 0;

  for (const item of due) {
    try {
      await syncOne(item);
      processed++;
    } catch (err) {
      errors++;
      await markError(item.integration_id, item.entity_type, err);
    }
  }

  return { processed, errors };
}

async function syncOne(item: DueIntegration): Promise<void> {
  if (item.entity_type !== "contacts") return; // v1a contacts only
  const adapter = getAdapter(item.provider);
  const supabase = serviceClient();

  const cursor: SyncCursor | undefined =
    item.last_cursor && item.cursor_type
      ? { raw: item.last_cursor, type: item.cursor_type }
      : undefined;

  let count = 0;
  let lastUpdatedAt: string | null = null;

  await callWithRefresh(
    adapter,
    item.credentials,
    async (creds) => {
      for await (const contact of adapter.pullContacts(creds, cursor)) {
        await upsertExternalContact({
          organizationId: item.organization_id,
          provider: item.provider,
          contact,
        });
        count++;
        if (
          !lastUpdatedAt ||
          contact.external_updated_at > lastUpdatedAt
        ) {
          lastUpdatedAt = contact.external_updated_at;
        }
      }
    },
    async (refreshed) => {
      await supabase
        .from("integrations")
        .update({ credentials: refreshed })
        .eq("id", item.integration_id);
    },
  );

  const newCursor: SyncCursor | null = lastUpdatedAt
    ? { raw: lastUpdatedAt, type: "timestamp" }
    : null;

  const nextPoll = new Date(Date.now() + POLL_INTERVAL_MIN * 60_000).toISOString();

  await supabase
    .from("crm_sync_state")
    .update({
      last_cursor: newCursor?.raw ?? item.last_cursor,
      cursor_type: newCursor?.type ?? item.cursor_type,
      last_delta_sync_at: new Date().toISOString(),
      next_poll_at: nextPoll,
      consecutive_errors: 0,
    })
    .eq("integration_id", item.integration_id)
    .eq("entity_type", item.entity_type);

  await supabase.from("sync_log").insert({
    integration_id: item.integration_id,
    direction: "inbound",
    entity_type: item.entity_type,
    records_processed: count,
    records_created: count,
    completed_at: new Date().toISOString(),
  } as never);
}

async function markError(
  integrationId: string,
  entityType: "contacts" | "deals",
  err: unknown,
): Promise<void> {
  const supabase = serviceClient();
  const errors = await supabase
    .from("crm_sync_state")
    .select("consecutive_errors")
    .eq("integration_id", integrationId)
    .eq("entity_type", entityType)
    .single();

  const next = (errors.data?.consecutive_errors ?? 0) + 1;
  const backoffMin = Math.min(2 ** next * 5, MAX_BACKOFF_MIN);
  const nextPoll = new Date(Date.now() + backoffMin * 60_000).toISOString();

  await supabase
    .from("crm_sync_state")
    .update({
      consecutive_errors: next,
      next_poll_at: nextPoll,
    })
    .eq("integration_id", integrationId)
    .eq("entity_type", entityType);

  if (next >= 5) {
    await supabase
      .from("integrations")
      .update({ status: "error", error_detail: String(err) })
      .eq("id", integrationId);
  }

  await supabase.from("sync_log").insert({
    integration_id: integrationId,
    direction: "inbound",
    entity_type: entityType,
    records_processed: 0,
    errors: 1,
    error_details: { message: String(err) },
    completed_at: new Date().toISOString(),
  } as never);
}
```

- [ ] **Step 2: Add the supporting Postgres function**

Append to `roi-plus/supabase/migrations/00009_crm_bridge.sql`:
```sql
-- ------------------------------------------------------------
-- RPC: select due sync states with joined integration data
-- ------------------------------------------------------------
create or replace function public.get_due_sync_states(batch_size int)
returns table (
  integration_id uuid,
  organization_id uuid,
  provider text,
  credentials jsonb,
  entity_type text,
  last_cursor text,
  cursor_type text,
  consecutive_errors int
)
language sql
security definer
as $$
  select
    s.integration_id,
    i.organization_id,
    i.provider,
    i.credentials,
    s.entity_type,
    s.last_cursor,
    s.cursor_type,
    s.consecutive_errors
  from public.crm_sync_state s
  join public.integrations i on i.id = s.integration_id
  where s.next_poll_at <= now()
    and s.consecutive_errors < 5
    and i.status = 'connected'
  order by s.next_poll_at asc
  limit batch_size;
$$;
```

- [ ] **Step 3: Re-apply migration**

```bash
cd roi-plus && npx supabase db reset
```

- [ ] **Step 4: Implement cron route**

Create `roi-plus/app/api/cron/crm-sync/route.ts`:
```typescript
import { NextRequest, NextResponse } from "next/server";
import { runSyncCycle } from "@/lib/crm/sync-engine";

export const runtime = "nodejs";
export const maxDuration = 60;

export async function GET(req: NextRequest) {
  if (req.headers.get("authorization") !== `Bearer ${process.env.CRON_SECRET}`) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }
  try {
    const result = await runSyncCycle();
    return NextResponse.json(result);
  } catch (err) {
    return NextResponse.json(
      { error: err instanceof Error ? err.message : "sync failed" },
      { status: 500 },
    );
  }
}
```

- [ ] **Step 5: Add cron schedule**

Create or modify `roi-plus/vercel.json`:
```json
{
  "crons": [
    { "path": "/api/cron/crm-sync", "schedule": "* * * * *" }
  ]
}
```

- [ ] **Step 6: Commit**

```bash
git add roi-plus/lib/crm/sync-engine.ts roi-plus/app/api/cron/crm-sync/route.ts roi-plus/vercel.json roi-plus/supabase/migrations/00009_crm_bridge.sql
git commit -m "feat(crm): sync engine cron with FUB end-to-end"
```

---

## Task 8: Write-Back Integration in Contact Handlers

**Files:**
- Modify: `roi-plus/lib/jarvis/handlers/contact-handlers.ts`
- Create: `roi-plus/lib/crm/write-back.ts`

- [ ] **Step 1: Create write-back helper**

Create `roi-plus/lib/crm/write-back.ts`:
```typescript
import "server-only";
import { serviceClient } from "@/lib/supabase/service";
import { getAdapter } from "./registry";
import { callWithRefresh } from "./auth-wrapper";
import type { ContactPayload, ActivityPayload } from "./adapter";

interface WriteBackResult {
  externalId?: string;
  skipped?: boolean;
  error?: string;
}

/**
 * If the user's org has a connected CRM, push this contact to it
 * and return the external_id for storing on the local contacts row.
 * Returns skipped=true if no CRM connected. Returns error on failure
 * (caller should not roll back the local insert).
 */
export async function writeBackContact(
  organizationId: string,
  contact: ContactPayload,
): Promise<WriteBackResult> {
  const supabase = serviceClient();

  const { data: integration } = await supabase
    .from("integrations")
    .select("*")
    .eq("organization_id", organizationId)
    .eq("type", "crm")
    .eq("status", "connected")
    .maybeSingle();

  if (!integration) return { skipped: true };

  try {
    const adapter = getAdapter(integration.provider as "fub" | "kvcore" | "hubspot");
    const result = await callWithRefresh(
      adapter,
      integration.credentials,
      (creds) => adapter.upsertContact(creds, contact),
      async (refreshed) => {
        await supabase
          .from("integrations")
          .update({ credentials: refreshed })
          .eq("id", integration.id);
      },
    );

    await supabase.from("sync_log").insert({
      integration_id: integration.id,
      direction: "outbound",
      entity_type: "contacts",
      records_processed: 1,
      records_created: 1,
      completed_at: new Date().toISOString(),
    } as never);

    return { externalId: result.externalId };
  } catch (err) {
    const msg = err instanceof Error ? err.message : "write-back failed";
    await supabase.from("sync_log").insert({
      integration_id: integration.id,
      direction: "outbound",
      entity_type: "contacts",
      records_processed: 1,
      errors: 1,
      error_details: { message: msg },
      completed_at: new Date().toISOString(),
    } as never);
    return { error: msg };
  }
}

export async function writeBackActivity(
  organizationId: string,
  externalContactId: string,
  activity: ActivityPayload,
): Promise<WriteBackResult> {
  const supabase = serviceClient();
  const { data: integration } = await supabase
    .from("integrations")
    .select("*")
    .eq("organization_id", organizationId)
    .eq("type", "crm")
    .eq("status", "connected")
    .maybeSingle();
  if (!integration) return { skipped: true };

  try {
    const adapter = getAdapter(integration.provider as "fub" | "kvcore" | "hubspot");
    await callWithRefresh(
      adapter,
      integration.credentials,
      (creds) => adapter.logActivity(creds, externalContactId, activity),
      async (refreshed) => {
        await supabase
          .from("integrations")
          .update({ credentials: refreshed })
          .eq("id", integration.id);
      },
    );
    return { skipped: false };
  } catch (err) {
    const msg = err instanceof Error ? err.message : "activity write-back failed";
    return { error: msg };
  }
}
```

- [ ] **Step 2: Integrate into handleCreateContact**

In `roi-plus/lib/jarvis/handlers/contact-handlers.ts`, find the `handleCreateContact` function. Locate the line `const { data: contact, error } = await context.supabase.from("contacts").insert(insertData as any).select().single();` and after the success branch (`if (error) return ...`), add this block before the return statement:

```typescript
  // Write-back to external CRM if connected
  const writeBack = await writeBackContact(context.organizationId, {
    first_name: firstName,
    last_name: data.last_name as string | undefined,
    email: data.email as string | undefined,
    phone: data.phone as string | undefined,
    source: data.source as string | undefined,
    stage: data.stage as string | undefined,
  });
  if (writeBack.externalId) {
    await context.supabase
      .from("contacts")
      .update({
        external_crm_id: writeBack.externalId,
        external_synced_at: new Date().toISOString(),
      })
      .eq("id", contact.id);
  }
```

Add the import at the top of the file:
```typescript
import { writeBackContact } from "@/lib/crm/write-back";
```

- [ ] **Step 3: Type-check**

```bash
cd roi-plus && npx tsc --noEmit
```
Expected: no errors.

- [ ] **Step 4: Commit**

```bash
git add roi-plus/lib/crm/write-back.ts roi-plus/lib/jarvis/handlers/contact-handlers.ts
git commit -m "feat(crm): wire write-back into contact creation handler"
```

---

## Task 9: kvCORE Adapter + OAuth Callback

**Files:**
- Create: `roi-plus/lib/crm/adapters/kvcore-adapter.ts`
- Create: `roi-plus/app/api/integrations/kvcore/callback/route.ts`
- Modify: `roi-plus/lib/crm/registry.ts`

- [ ] **Step 1: Implement kvCORE adapter**

Create `roi-plus/lib/crm/adapters/kvcore-adapter.ts`:
```typescript
import "server-only";
import type {
  CrmAdapter,
  AuthCredentials,
  AuthInput,
  AuthResult,
  AdapterCapabilities,
  ContactPayload,
  ActivityPayload,
  ExternalContact,
  ExternalDeal,
  SyncCursor,
} from "../adapter";

const BASE = "https://api.insiderealestate.com";
const TOKEN_URL = "https://api.insiderealestate.com/oauth/token";

const KVCORE_CAPS: AdapterCapabilities = {
  hasOAuth: true,
  supportsCustomFields: false,
  supportsActivityLog: true,
  rateLimitPerMin: 120,
  contactEntityName: "lead",
  dealEntityName: "opportunity",
};

async function kvFetch(
  token: string,
  path: string,
  init?: RequestInit,
): Promise<unknown> {
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    const err = new Error(`kvCORE ${res.status} ${path}`) as Error & { status: number };
    err.status = res.status;
    throw err;
  }
  return res.json();
}

interface KvLead {
  id: string;
  firstName?: string;
  lastName?: string;
  email?: string;
  phone?: string;
  status?: string;
  source?: string;
  updatedAt?: string;
}

function mapLead(l: KvLead): ExternalContact {
  return {
    external_id: l.id,
    first_name: l.firstName ?? "",
    last_name: l.lastName,
    email: l.email,
    phone: l.phone,
    stage: l.status,
    source: l.source,
    external_updated_at: l.updatedAt ?? new Date().toISOString(),
    raw: l as Record<string, unknown>,
  };
}

async function* pullContactsImpl(
  creds: AuthCredentials,
  cursor?: SyncCursor,
): AsyncIterable<ExternalContact> {
  if (!creds.access_token) throw new Error("kvCORE: missing access_token");
  let path = "/v1.0/Leads?limit=100";
  if (cursor?.type === "timestamp") {
    path += `&updatedAfter=${encodeURIComponent(cursor.raw)}`;
  }
  while (path) {
    const data = (await kvFetch(creds.access_token, path)) as {
      leads?: KvLead[];
      nextPage?: string | null;
    };
    for (const l of data.leads ?? []) yield mapLead(l);
    path = data.nextPage ? data.nextPage.replace(BASE, "") : "";
  }
}

async function* pullDealsImpl(
  creds: AuthCredentials,
  cursor?: SyncCursor,
): AsyncIterable<ExternalDeal> {
  if (!creds.access_token) throw new Error("kvCORE: missing access_token");
  let path = "/v1.0/Opportunities?limit=100";
  if (cursor?.type === "timestamp") {
    path += `&updatedAfter=${encodeURIComponent(cursor.raw)}`;
  }
  while (path) {
    const data = (await kvFetch(creds.access_token, path)) as {
      opportunities?: Array<{
        id: string;
        propertyAddress?: string;
        amount?: number;
        status?: string;
        leadId?: string;
        updatedAt?: string;
      }>;
      nextPage?: string | null;
    };
    for (const o of data.opportunities ?? []) {
      yield {
        external_id: o.id,
        property_address: o.propertyAddress,
        contract_price: o.amount,
        status: o.status,
        contact_external_id: o.leadId,
        external_updated_at: o.updatedAt ?? new Date().toISOString(),
        raw: o as Record<string, unknown>,
      };
    }
    path = data.nextPage ? data.nextPage.replace(BASE, "") : "";
  }
}

export const kvcoreAdapter: CrmAdapter = {
  provider: "kvcore",
  capabilities: KVCORE_CAPS,

  async authenticate(input: AuthInput): Promise<AuthResult> {
    const code = input.code;
    const redirectUri = input.redirect_uri;
    if (!code || !redirectUri) throw new Error("kvCORE: code + redirect_uri required");

    const res = await fetch(TOKEN_URL, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({
        grant_type: "authorization_code",
        code,
        redirect_uri: redirectUri,
        client_id: process.env.KVCORE_CLIENT_ID ?? "",
        client_secret: process.env.KVCORE_CLIENT_SECRET ?? "",
      }),
    });
    if (!res.ok) throw new Error(`kvCORE auth failed: ${res.status}`);
    const data = (await res.json()) as {
      access_token: string;
      refresh_token: string;
      expires_in: number;
    };

    return {
      credentials: {
        access_token: data.access_token,
        refresh_token: data.refresh_token,
        expires_at: new Date(Date.now() + data.expires_in * 1000).toISOString(),
      },
      capabilities: KVCORE_CAPS,
    };
  },

  async refreshAuth(creds: AuthCredentials): Promise<AuthCredentials> {
    if (!creds.refresh_token) throw new Error("kvCORE: missing refresh_token");
    const res = await fetch(TOKEN_URL, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({
        grant_type: "refresh_token",
        refresh_token: creds.refresh_token,
        client_id: process.env.KVCORE_CLIENT_ID ?? "",
        client_secret: process.env.KVCORE_CLIENT_SECRET ?? "",
      }),
    });
    if (!res.ok) throw new Error(`kvCORE refresh failed: ${res.status}`);
    const data = (await res.json()) as {
      access_token: string;
      refresh_token?: string;
      expires_in: number;
    };
    return {
      access_token: data.access_token,
      refresh_token: data.refresh_token ?? creds.refresh_token,
      expires_at: new Date(Date.now() + data.expires_in * 1000).toISOString(),
    };
  },

  pullContacts: pullContactsImpl,
  pullDeals: pullDealsImpl,

  async upsertContact(
    creds: AuthCredentials,
    contact: ContactPayload,
  ): Promise<{ externalId: string }> {
    if (!creds.access_token) throw new Error("kvCORE: missing access_token");
    const data = (await kvFetch(creds.access_token, "/v1.0/Leads", {
      method: "POST",
      body: JSON.stringify({
        firstName: contact.first_name,
        lastName: contact.last_name,
        email: contact.email,
        phone: contact.phone,
        source: contact.source,
        status: contact.stage,
      }),
    })) as { id: string };
    return { externalId: data.id };
  },

  async logActivity(
    creds: AuthCredentials,
    externalContactId: string,
    activity: ActivityPayload,
  ): Promise<void> {
    if (!creds.access_token) throw new Error("kvCORE: missing access_token");
    await kvFetch(creds.access_token, "/v1.0/Notes", {
      method: "POST",
      body: JSON.stringify({
        leadId: externalContactId,
        body: activity.content,
        type: activity.type,
      }),
    });
  },
};
```

- [ ] **Step 2: Register kvCORE in the adapter registry**

In `roi-plus/lib/crm/registry.ts`, add the import and registration:
```typescript
import { kvcoreAdapter } from "./adapters/kvcore-adapter";
// ...
registry.set("kvcore", kvcoreAdapter);
```

- [ ] **Step 3: Implement OAuth callback route**

Create `roi-plus/app/api/integrations/kvcore/callback/route.ts`:
```typescript
import { NextRequest, NextResponse } from "next/server";
import { createServerSupabaseClient } from "@/lib/supabase/server";
import { serviceClient } from "@/lib/supabase/service";
import { kvcoreAdapter } from "@/lib/crm/adapters/kvcore-adapter";

export const runtime = "nodejs";

export async function GET(req: NextRequest) {
  const supabase = await createServerSupabaseClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (!user) {
    return NextResponse.redirect(new URL("/login", req.url));
  }

  const code = req.nextUrl.searchParams.get("code");
  const error = req.nextUrl.searchParams.get("error");
  if (error) {
    return NextResponse.redirect(
      new URL(`/settings/integrations?error=${encodeURIComponent(error)}`, req.url),
    );
  }
  if (!code) {
    return NextResponse.redirect(
      new URL("/settings/integrations?error=no_code", req.url),
    );
  }

  // Exchange code for tokens
  const result = await kvcoreAdapter.authenticate({
    code,
    redirect_uri: process.env.KVCORE_REDIRECT_URI ?? "",
  });

  // Look up org
  const { data: profile } = await supabase
    .from("users")
    .select("organization_id")
    .eq("id", user.id)
    .single();
  if (!profile?.organization_id) {
    return NextResponse.redirect(
      new URL("/settings/integrations?error=no_org", req.url),
    );
  }

  const svc = serviceClient();
  const { data: integration } = await svc
    .from("integrations")
    .upsert(
      {
        organization_id: profile.organization_id,
        user_id: user.id,
        provider: "kvcore",
        type: "crm",
        credentials: result.credentials,
        capabilities: result.capabilities,
        status: "connected",
      },
      { onConflict: "organization_id,provider" },
    )
    .select()
    .single();

  // Initialize sync state for contacts
  if (integration) {
    await svc.from("crm_sync_state").upsert(
      {
        integration_id: integration.id,
        entity_type: "contacts",
        next_poll_at: new Date().toISOString(),
      },
      { onConflict: "integration_id,entity_type" },
    );
  }

  return NextResponse.redirect(
    new URL("/settings/integrations?connected=kvcore", req.url),
  );
}
```

- [ ] **Step 4: Add integrations unique constraint (so upsert works)**

Append to `roi-plus/supabase/migrations/00009_crm_bridge.sql`:
```sql
-- Unique constraint so connecting same CRM twice updates instead of duplicates
alter table public.integrations
  add constraint integrations_org_provider_unique
  unique (organization_id, provider);
```

Re-apply: `npx supabase db reset`.

- [ ] **Step 5: Type-check**

```bash
cd roi-plus && npx tsc --noEmit
```

- [ ] **Step 6: Commit**

```bash
git add roi-plus/lib/crm/adapters/kvcore-adapter.ts roi-plus/app/api/integrations/kvcore/callback/route.ts roi-plus/lib/crm/registry.ts roi-plus/supabase/migrations/00009_crm_bridge.sql
git commit -m "feat(crm): add kvCORE adapter and OAuth callback"
```

---

## Task 10: HubSpot Adapter + OAuth Callback

**Files:**
- Create: `roi-plus/lib/crm/adapters/hubspot-adapter.ts`
- Create: `roi-plus/app/api/integrations/hubspot/callback/route.ts`
- Modify: `roi-plus/lib/crm/registry.ts`

- [ ] **Step 1: Implement HubSpot adapter**

Create `roi-plus/lib/crm/adapters/hubspot-adapter.ts`:
```typescript
import "server-only";
import type {
  CrmAdapter,
  AuthCredentials,
  AuthInput,
  AuthResult,
  AdapterCapabilities,
  ContactPayload,
  ActivityPayload,
  ExternalContact,
  ExternalDeal,
  SyncCursor,
} from "../adapter";

const BASE = "https://api.hubapi.com";
const TOKEN_URL = "https://api.hubapi.com/oauth/v1/token";

const HUBSPOT_CAPS: AdapterCapabilities = {
  hasOAuth: true,
  supportsCustomFields: true,
  supportsActivityLog: true,
  rateLimitPerMin: 600,
  contactEntityName: "contact",
  dealEntityName: "deal",
};

async function hsFetch(
  token: string,
  path: string,
  init?: RequestInit,
): Promise<unknown> {
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    const err = new Error(`HubSpot ${res.status} ${path}`) as Error & { status: number };
    err.status = res.status;
    throw err;
  }
  return res.json();
}

interface HsContactResult {
  id: string;
  properties: {
    firstname?: string;
    lastname?: string;
    email?: string;
    phone?: string;
    lifecyclestage?: string;
    hs_lead_status?: string;
    lastmodifieddate?: string;
  };
  updatedAt?: string;
}

function mapContact(c: HsContactResult): ExternalContact {
  return {
    external_id: c.id,
    first_name: c.properties.firstname ?? "",
    last_name: c.properties.lastname,
    email: c.properties.email,
    phone: c.properties.phone,
    stage: c.properties.lifecyclestage,
    source: c.properties.hs_lead_status,
    external_updated_at:
      c.properties.lastmodifieddate ??
      c.updatedAt ??
      new Date().toISOString(),
    raw: c as Record<string, unknown>,
  };
}

async function* pullContactsImpl(
  creds: AuthCredentials,
  cursor?: SyncCursor,
): AsyncIterable<ExternalContact> {
  if (!creds.access_token) throw new Error("HubSpot: missing access_token");
  let after = cursor?.type === "page_token" ? cursor.raw : undefined;

  while (true) {
    const params = new URLSearchParams({
      limit: "100",
      properties: "firstname,lastname,email,phone,lifecyclestage,hs_lead_status,lastmodifieddate",
    });
    if (after) params.set("after", after);

    const data = (await hsFetch(
      creds.access_token,
      `/crm/v3/objects/contacts?${params}`,
    )) as {
      results: HsContactResult[];
      paging?: { next?: { after: string } };
    };
    for (const c of data.results) yield mapContact(c);

    if (!data.paging?.next?.after) break;
    after = data.paging.next.after;
  }
}

async function* pullDealsImpl(
  creds: AuthCredentials,
  cursor?: SyncCursor,
): AsyncIterable<ExternalDeal> {
  if (!creds.access_token) throw new Error("HubSpot: missing access_token");
  let after = cursor?.type === "page_token" ? cursor.raw : undefined;

  while (true) {
    const params = new URLSearchParams({
      limit: "100",
      properties: "dealname,amount,dealstage,closedate,hs_lastmodifieddate",
    });
    if (after) params.set("after", after);

    const data = (await hsFetch(
      creds.access_token,
      `/crm/v3/objects/deals?${params}`,
    )) as {
      results: Array<{
        id: string;
        properties: {
          dealname?: string;
          amount?: string;
          dealstage?: string;
          hs_lastmodifieddate?: string;
        };
      }>;
      paging?: { next?: { after: string } };
    };
    for (const d of data.results) {
      yield {
        external_id: d.id,
        property_address: d.properties.dealname,
        contract_price: d.properties.amount ? Number(d.properties.amount) : undefined,
        status: d.properties.dealstage,
        external_updated_at:
          d.properties.hs_lastmodifieddate ?? new Date().toISOString(),
        raw: d as Record<string, unknown>,
      };
    }
    if (!data.paging?.next?.after) break;
    after = data.paging.next.after;
  }
}

export const hubspotAdapter: CrmAdapter = {
  provider: "hubspot",
  capabilities: HUBSPOT_CAPS,

  async authenticate(input: AuthInput): Promise<AuthResult> {
    const code = input.code;
    const redirectUri = input.redirect_uri;
    if (!code || !redirectUri) throw new Error("HubSpot: code + redirect_uri required");

    const res = await fetch(TOKEN_URL, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({
        grant_type: "authorization_code",
        code,
        redirect_uri: redirectUri,
        client_id: process.env.HUBSPOT_CLIENT_ID ?? "",
        client_secret: process.env.HUBSPOT_CLIENT_SECRET ?? "",
      }),
    });
    if (!res.ok) throw new Error(`HubSpot auth failed: ${res.status}`);
    const data = (await res.json()) as {
      access_token: string;
      refresh_token: string;
      expires_in: number;
      hub_id?: number;
    };

    return {
      credentials: {
        access_token: data.access_token,
        refresh_token: data.refresh_token,
        expires_at: new Date(Date.now() + data.expires_in * 1000).toISOString(),
        portal_id: data.hub_id ? String(data.hub_id) : undefined,
      },
      capabilities: HUBSPOT_CAPS,
    };
  },

  async refreshAuth(creds: AuthCredentials): Promise<AuthCredentials> {
    if (!creds.refresh_token) throw new Error("HubSpot: missing refresh_token");
    const res = await fetch(TOKEN_URL, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({
        grant_type: "refresh_token",
        refresh_token: creds.refresh_token,
        client_id: process.env.HUBSPOT_CLIENT_ID ?? "",
        client_secret: process.env.HUBSPOT_CLIENT_SECRET ?? "",
      }),
    });
    if (!res.ok) throw new Error(`HubSpot refresh failed: ${res.status}`);
    const data = (await res.json()) as {
      access_token: string;
      refresh_token: string;
      expires_in: number;
    };
    return {
      access_token: data.access_token,
      refresh_token: data.refresh_token,
      expires_at: new Date(Date.now() + data.expires_in * 1000).toISOString(),
      portal_id: creds.portal_id,
    };
  },

  pullContacts: pullContactsImpl,
  pullDeals: pullDealsImpl,

  async upsertContact(
    creds: AuthCredentials,
    contact: ContactPayload,
  ): Promise<{ externalId: string }> {
    if (!creds.access_token) throw new Error("HubSpot: missing access_token");
    const data = (await hsFetch(creds.access_token, "/crm/v3/objects/contacts", {
      method: "POST",
      body: JSON.stringify({
        properties: {
          firstname: contact.first_name,
          lastname: contact.last_name,
          email: contact.email,
          phone: contact.phone,
          lifecyclestage: contact.stage,
        },
      }),
    })) as { id: string };
    return { externalId: data.id };
  },

  async logActivity(
    creds: AuthCredentials,
    externalContactId: string,
    activity: ActivityPayload,
  ): Promise<void> {
    if (!creds.access_token) throw new Error("HubSpot: missing access_token");
    // Create a note and associate with contact
    await hsFetch(creds.access_token, "/crm/v3/objects/notes", {
      method: "POST",
      body: JSON.stringify({
        properties: {
          hs_note_body: activity.content,
          hs_timestamp: new Date(activity.occurred_at).getTime(),
        },
        associations: [
          {
            to: { id: externalContactId },
            types: [
              {
                associationCategory: "HUBSPOT_DEFINED",
                associationTypeId: 202, // note → contact
              },
            ],
          },
        ],
      }),
    });
  },
};
```

- [ ] **Step 2: Register HubSpot in registry**

In `roi-plus/lib/crm/registry.ts`, add:
```typescript
import { hubspotAdapter } from "./adapters/hubspot-adapter";
// ...
registry.set("hubspot", hubspotAdapter);
```

- [ ] **Step 3: Implement OAuth callback**

Create `roi-plus/app/api/integrations/hubspot/callback/route.ts`:
```typescript
import { NextRequest, NextResponse } from "next/server";
import { createServerSupabaseClient } from "@/lib/supabase/server";
import { serviceClient } from "@/lib/supabase/service";
import { hubspotAdapter } from "@/lib/crm/adapters/hubspot-adapter";

export const runtime = "nodejs";

export async function GET(req: NextRequest) {
  const supabase = await createServerSupabaseClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return NextResponse.redirect(new URL("/login", req.url));

  const code = req.nextUrl.searchParams.get("code");
  const error = req.nextUrl.searchParams.get("error");
  if (error) {
    return NextResponse.redirect(
      new URL(`/settings/integrations?error=${encodeURIComponent(error)}`, req.url),
    );
  }
  if (!code) {
    return NextResponse.redirect(
      new URL("/settings/integrations?error=no_code", req.url),
    );
  }

  const result = await hubspotAdapter.authenticate({
    code,
    redirect_uri: process.env.HUBSPOT_REDIRECT_URI ?? "",
  });

  const { data: profile } = await supabase
    .from("users")
    .select("organization_id")
    .eq("id", user.id)
    .single();
  if (!profile?.organization_id) {
    return NextResponse.redirect(
      new URL("/settings/integrations?error=no_org", req.url),
    );
  }

  const svc = serviceClient();
  const { data: integration } = await svc
    .from("integrations")
    .upsert(
      {
        organization_id: profile.organization_id,
        user_id: user.id,
        provider: "hubspot",
        type: "crm",
        credentials: result.credentials,
        capabilities: result.capabilities,
        status: "connected",
      },
      { onConflict: "organization_id,provider" },
    )
    .select()
    .single();

  if (integration) {
    await svc.from("crm_sync_state").upsert(
      {
        integration_id: integration.id,
        entity_type: "contacts",
        next_poll_at: new Date().toISOString(),
      },
      { onConflict: "integration_id,entity_type" },
    );
  }

  return NextResponse.redirect(
    new URL("/settings/integrations?connected=hubspot", req.url),
  );
}
```

- [ ] **Step 4: Type-check**

```bash
cd roi-plus && npx tsc --noEmit
```

- [ ] **Step 5: Commit**

```bash
git add roi-plus/lib/crm/adapters/hubspot-adapter.ts roi-plus/app/api/integrations/hubspot/callback/route.ts roi-plus/lib/crm/registry.ts
git commit -m "feat(crm): add HubSpot adapter and OAuth callback"
```

---

## Task 11: Settings → Integrations Page

**Files:**
- Create: `roi-plus/app/(app)/settings/integrations/page.tsx`
- Create: `roi-plus/app/api/integrations/fub/connect/route.ts`
- Create: `roi-plus/app/api/integrations/[id]/disconnect/route.ts`

- [ ] **Step 1: Create FUB connect endpoint (API key form)**

Create `roi-plus/app/api/integrations/fub/connect/route.ts`:
```typescript
import { NextRequest, NextResponse } from "next/server";
import { createServerSupabaseClient } from "@/lib/supabase/server";
import { serviceClient } from "@/lib/supabase/service";
import { fubAdapter } from "@/lib/crm/adapters/fub-adapter";

export const runtime = "nodejs";

export async function POST(req: NextRequest) {
  const supabase = await createServerSupabaseClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const { api_key } = await req.json();
  if (!api_key) return NextResponse.json({ error: "api_key required" }, { status: 400 });

  let result;
  try {
    result = await fubAdapter.authenticate({ api_key });
  } catch {
    return NextResponse.json({ error: "Invalid API key" }, { status: 400 });
  }

  const { data: profile } = await supabase
    .from("users")
    .select("organization_id")
    .eq("id", user.id)
    .single();
  if (!profile?.organization_id) {
    return NextResponse.json({ error: "No organization" }, { status: 400 });
  }

  const svc = serviceClient();
  const { data: integration } = await svc
    .from("integrations")
    .upsert(
      {
        organization_id: profile.organization_id,
        user_id: user.id,
        provider: "fub",
        type: "crm",
        credentials: result.credentials,
        capabilities: result.capabilities,
        status: "connected",
      },
      { onConflict: "organization_id,provider" },
    )
    .select()
    .single();

  if (integration) {
    await svc.from("crm_sync_state").upsert(
      {
        integration_id: integration.id,
        entity_type: "contacts",
        next_poll_at: new Date().toISOString(),
      },
      { onConflict: "integration_id,entity_type" },
    );
  }

  return NextResponse.json({ ok: true });
}
```

- [ ] **Step 2: Create disconnect endpoint**

Create `roi-plus/app/api/integrations/[id]/disconnect/route.ts`:
```typescript
import { NextRequest, NextResponse } from "next/server";
import { createServerSupabaseClient } from "@/lib/supabase/server";
import { serviceClient } from "@/lib/supabase/service";

export const runtime = "nodejs";

export async function POST(
  req: NextRequest,
  ctx: { params: Promise<{ id: string }> },
) {
  const { id } = await ctx.params;
  const supabase = await createServerSupabaseClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const { data: profile } = await supabase
    .from("users")
    .select("organization_id")
    .eq("id", user.id)
    .single();
  if (!profile?.organization_id) {
    return NextResponse.json({ error: "No organization" }, { status: 400 });
  }

  const svc = serviceClient();
  await svc
    .from("integrations")
    .update({ status: "disconnected" })
    .eq("id", id)
    .eq("organization_id", profile.organization_id);

  return NextResponse.json({ ok: true });
}
```

- [ ] **Step 3: Create the Settings → Integrations page**

Create `roi-plus/app/(app)/settings/integrations/page.tsx`:
```typescript
import { createServerSupabaseClient } from "@/lib/supabase/server";
import { redirect } from "next/navigation";
import { ConnectFubForm, ConnectOAuthButton, DisconnectButton } from "./client";

interface IntegrationRow {
  id: string;
  provider: string;
  status: string;
  last_sync_at: string | null;
}

export default async function IntegrationsPage() {
  const supabase = await createServerSupabaseClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) redirect("/login");

  const { data: profile } = await supabase
    .from("users")
    .select("organization_id")
    .eq("id", user.id)
    .single();

  const { data: integrations } = await supabase
    .from("integrations")
    .select("id, provider, status, last_sync_at")
    .eq("organization_id", profile?.organization_id ?? "")
    .eq("type", "crm")
    .returns<IntegrationRow[]>();

  const byProvider = Object.fromEntries(
    (integrations ?? []).map((i) => [i.provider, i]),
  );

  const kvcoreOauth = `https://api.insiderealestate.com/oauth/authorize?response_type=code&client_id=${process.env.KVCORE_CLIENT_ID}&redirect_uri=${encodeURIComponent(
    process.env.KVCORE_REDIRECT_URI ?? "",
  )}`;
  const hubspotOauth = `https://app.hubspot.com/oauth/authorize?client_id=${process.env.HUBSPOT_CLIENT_ID}&redirect_uri=${encodeURIComponent(
    process.env.HUBSPOT_REDIRECT_URI ?? "",
  )}&scope=crm.objects.contacts.read%20crm.objects.contacts.write%20crm.objects.deals.read%20crm.objects.notes.write`;

  return (
    <div className="max-w-2xl space-y-6 p-6">
      <h1 className="text-2xl font-semibold">Integrations</h1>
      <p className="text-sm text-muted-foreground">
        Connect your CRM. ROI mirrors contacts and pushes Roy's actions back automatically.
      </p>

      {/* FUB */}
      <div className="rounded-lg border p-5 space-y-3">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="font-medium">Follow Up Boss</h3>
            <p className="text-xs text-muted-foreground">
              {byProvider.fub?.status === "connected"
                ? `Connected · last sync ${byProvider.fub.last_sync_at ?? "never"}`
                : "Not connected"}
            </p>
          </div>
          {byProvider.fub?.status === "connected" ? (
            <DisconnectButton id={byProvider.fub.id} />
          ) : null}
        </div>
        {byProvider.fub?.status !== "connected" && <ConnectFubForm />}
      </div>

      {/* kvCORE */}
      <div className="rounded-lg border p-5 space-y-3">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="font-medium">kvCORE</h3>
            <p className="text-xs text-muted-foreground">
              {byProvider.kvcore?.status === "connected"
                ? `Connected · last sync ${byProvider.kvcore.last_sync_at ?? "never"}`
                : "Not connected"}
            </p>
          </div>
          {byProvider.kvcore?.status === "connected" ? (
            <DisconnectButton id={byProvider.kvcore.id} />
          ) : (
            <ConnectOAuthButton href={kvcoreOauth} label="Connect kvCORE" />
          )}
        </div>
      </div>

      {/* HubSpot */}
      <div className="rounded-lg border p-5 space-y-3">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="font-medium">HubSpot</h3>
            <p className="text-xs text-muted-foreground">
              {byProvider.hubspot?.status === "connected"
                ? `Connected · last sync ${byProvider.hubspot.last_sync_at ?? "never"}`
                : "Not connected"}
            </p>
          </div>
          {byProvider.hubspot?.status === "connected" ? (
            <DisconnectButton id={byProvider.hubspot.id} />
          ) : (
            <ConnectOAuthButton href={hubspotOauth} label="Connect HubSpot" />
          )}
        </div>
      </div>
    </div>
  );
}
```

- [ ] **Step 4: Create the client components for the page**

Create `roi-plus/app/(app)/settings/integrations/client.tsx`:
```typescript
"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

export function ConnectFubForm() {
  const router = useRouter();
  const [key, setKey] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    const res = await fetch("/api/integrations/fub/connect", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ api_key: key }),
    });
    setBusy(false);
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      setError(body.error ?? "Failed to connect");
      return;
    }
    router.refresh();
  }

  return (
    <form onSubmit={submit} className="space-y-2">
      <input
        type="password"
        placeholder="FUB API key"
        value={key}
        onChange={(e) => setKey(e.target.value)}
        className="w-full rounded-md border px-3 py-2 text-sm"
      />
      <button
        type="submit"
        disabled={busy || !key}
        className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground disabled:opacity-50"
      >
        {busy ? "Connecting..." : "Connect"}
      </button>
      {error && <p className="text-xs text-destructive">{error}</p>}
    </form>
  );
}

export function ConnectOAuthButton({ href, label }: { href: string; label: string }) {
  return (
    <a
      href={href}
      className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground"
    >
      {label}
    </a>
  );
}

export function DisconnectButton({ id }: { id: string }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);

  async function disconnect() {
    setBusy(true);
    await fetch(`/api/integrations/${id}/disconnect`, { method: "POST" });
    setBusy(false);
    router.refresh();
  }

  return (
    <button
      onClick={disconnect}
      disabled={busy}
      className="rounded-md border px-3 py-1.5 text-sm hover:bg-muted"
    >
      {busy ? "..." : "Disconnect"}
    </button>
  );
}
```

- [ ] **Step 5: Type-check**

```bash
cd roi-plus && npx tsc --noEmit
```

- [ ] **Step 6: Commit**

```bash
git add roi-plus/app/api/integrations/fub/connect/route.ts roi-plus/app/api/integrations/\[id\]/disconnect/route.ts roi-plus/app/\(app\)/settings/integrations/
git commit -m "feat(crm): add Settings Integrations page with connect/disconnect flows"
```

---

## Task 12: Sync Status Badge in App Shell

**Files:**
- Create: `roi-plus/components/sync-status-badge.tsx`
- Create: `roi-plus/app/api/sync/status/route.ts`
- Modify: the app shell layout (likely `roi-plus/app/(app)/layout.tsx`)

- [ ] **Step 1: Create the status API endpoint**

Create `roi-plus/app/api/sync/status/route.ts`:
```typescript
import { NextResponse } from "next/server";
import { createServerSupabaseClient } from "@/lib/supabase/server";

export async function GET() {
  const supabase = await createServerSupabaseClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const { data: profile } = await supabase
    .from("users")
    .select("organization_id")
    .eq("id", user.id)
    .single();

  const { data: integration } = await supabase
    .from("integrations")
    .select("id, provider, status, last_sync_at, sync_health")
    .eq("organization_id", profile?.organization_id ?? "")
    .eq("type", "crm")
    .eq("status", "connected")
    .maybeSingle();

  if (!integration) {
    return NextResponse.json({ state: "no_crm" });
  }

  const lastSync = integration.last_sync_at ? new Date(integration.last_sync_at) : null;
  const ageMin = lastSync ? (Date.now() - lastSync.getTime()) / 60_000 : Infinity;

  let state: "fresh" | "stale" | "error" = "fresh";
  if (integration.sync_health === "failed") state = "error";
  else if (ageMin > 60) state = "error";
  else if (ageMin > 30) state = "stale";

  return NextResponse.json({
    state,
    provider: integration.provider,
    last_sync_at: integration.last_sync_at,
  });
}
```

- [ ] **Step 2: Create the badge component**

Create `roi-plus/components/sync-status-badge.tsx`:
```typescript
"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

interface Status {
  state: "fresh" | "stale" | "error" | "no_crm";
  provider?: string;
  last_sync_at?: string | null;
}

export function SyncStatusBadge() {
  const [status, setStatus] = useState<Status | null>(null);

  useEffect(() => {
    let mounted = true;
    async function poll() {
      const res = await fetch("/api/sync/status");
      if (!res.ok) return;
      const data = (await res.json()) as Status;
      if (mounted) setStatus(data);
    }
    poll();
    const id = setInterval(poll, 60_000); // poll every minute
    return () => {
      mounted = false;
      clearInterval(id);
    };
  }, []);

  if (!status || status.state === "no_crm") return null;

  const color =
    status.state === "fresh" ? "bg-green-500"
    : status.state === "stale" ? "bg-yellow-500"
    : "bg-red-500";

  const label =
    status.state === "fresh" ? `${status.provider} synced`
    : status.state === "stale" ? `${status.provider} sync stale`
    : `${status.provider} sync error`;

  return (
    <Link
      href="/settings/integrations"
      title={status.last_sync_at ? `Last sync: ${new Date(status.last_sync_at).toLocaleString()}` : label}
      className="inline-flex items-center gap-1.5 text-xs text-muted-foreground hover:text-foreground"
    >
      <span className={`h-2 w-2 rounded-full ${color}`} />
      <span className="hidden sm:inline">{label}</span>
    </Link>
  );
}
```

- [ ] **Step 3: Mount the badge in the app shell**

Read `roi-plus/app/(app)/layout.tsx` (or whatever the app shell file is) to find the header area near the user avatar. Add:

```typescript
import { SyncStatusBadge } from "@/components/sync-status-badge";

// In the header JSX, near the user avatar:
<SyncStatusBadge />
```

- [ ] **Step 4: Type-check**

```bash
cd roi-plus && npx tsc --noEmit
```

- [ ] **Step 5: Commit**

```bash
git add roi-plus/app/api/sync/status/route.ts roi-plus/components/sync-status-badge.tsx roi-plus/app/\(app\)/layout.tsx
git commit -m "feat(crm): add sync status badge in app shell"
```

---

## Task 13: Capability Flag Injection in Roy's Prompt

**Files:**
- Modify: `roi-plus/lib/jarvis/prompts.ts`

- [ ] **Step 1: Locate the existing system prompt builder**

Read `roi-plus/lib/jarvis/prompts.ts` to find the function that constructs Roy's (currently Jarvis's) system prompt. Note its signature and return shape.

- [ ] **Step 2: Add CRM capability augmentation**

In `roi-plus/lib/jarvis/prompts.ts`, add this helper near the top of the file:

```typescript
import { serviceClient } from "@/lib/supabase/service";
import type { AdapterCapabilities } from "@/lib/crm/adapter";

interface ConnectedCrm {
  provider: string;
  capabilities: AdapterCapabilities;
}

async function getConnectedCrm(organizationId: string): Promise<ConnectedCrm | null> {
  const supabase = serviceClient();
  const { data } = await supabase
    .from("integrations")
    .select("provider, capabilities")
    .eq("organization_id", organizationId)
    .eq("type", "crm")
    .eq("status", "connected")
    .maybeSingle();
  return data as ConnectedCrm | null;
}

export function buildCrmContextSnippet(crm: ConnectedCrm | null): string {
  if (!crm) {
    return "No CRM connected. Roy can manage contacts only in ROI's local database.";
  }
  const caps = crm.capabilities;
  const lines = [
    `User's CRM: ${crm.provider}.`,
    `Use the term "${caps.contactEntityName}" for contacts and "${caps.dealEntityName}" for deals when speaking.`,
  ];
  if (caps.supportsActivityLog) {
    lines.push("You can log notes/activities to their CRM after taking actions.");
  } else {
    lines.push("You CANNOT log activities to their CRM (only to ROI locally).");
  }
  return lines.join(" ");
}
```

- [ ] **Step 3: Inject snippet into system prompt builder**

Find the existing `getVoiceSystemPrompt` (or equivalent) function in `prompts.ts`. Modify its signature to accept `organizationId`, and inject the CRM snippet:

```typescript
// Modify the existing function — add organizationId parameter and CRM context.
export async function getVoiceSystemPrompt(
  organizationId: string,
  marketContext: string,
): Promise<string> {
  const crm = await getConnectedCrm(organizationId);
  const crmSnippet = buildCrmContextSnippet(crm);

  return `${ROY_BASE_PROMPT}

USER CONTEXT:
${marketContext}

CRM CONTEXT:
${crmSnippet}
`;
}
```

(If the function name or return shape differs, preserve the existing behavior and only add the CRM snippet section. Do NOT change other aspects of the prompt.)

- [ ] **Step 4: Update callers of the prompt builder**

Find every call site of `getVoiceSystemPrompt` (likely in `app/api/jarvis/chat/route.ts` and `app/api/roi/chat/route.ts` if rebrand has landed). Pass `organizationId` to each.

Example pattern (in `app/api/jarvis/chat/route.ts`):
```typescript
const systemPrompt = await getVoiceSystemPrompt(profile.organization_id, marketContext);
```

- [ ] **Step 5: Type-check**

```bash
cd roi-plus && npx tsc --noEmit
```

- [ ] **Step 6: Commit**

```bash
git add roi-plus/lib/jarvis/prompts.ts roi-plus/app/api/jarvis/chat/route.ts
git commit -m "feat(roi): inject CRM capability context into Roy's system prompt"
```

---

## Task 14: End-to-End Validation

**Files:** none (validation only)

- [ ] **Step 1: Run all unit tests**

```bash
cd roi-plus && npx vitest run
```
Expected: all PASS — auth-wrapper (4), fub-adapter (6), upsert (4) = 14+ tests.

- [ ] **Step 2: Build to catch type errors**

```bash
npm run build
```
Expected: successful build, no TypeScript errors.

- [ ] **Step 3: Manual flow test — FUB**

Generate a personal API key in Follow Up Boss → Settings → API Keys.

1. `npm run dev`
2. Visit `/settings/integrations`
3. Paste API key → click Connect
4. Refresh page → status should read "Connected · last sync never" (sync hasn't run yet)
5. Trigger cron manually:
   ```bash
   curl http://localhost:3000/api/cron/crm-sync \
     -H "Authorization: Bearer $CRON_SECRET"
   ```
   Expected: `{"processed": 1, "errors": 0}`
6. Check DB:
   ```sql
   select count(*) from contacts where external_crm_source = 'fub';
   ```
   Expected: > 0 (your FUB contacts).
7. Talk to Roy: "Add a contact named Test User with phone 555-9999."
8. Check in FUB UI — Test User should appear within seconds.
9. Edit Test User in FUB (change last name).
10. Trigger cron again. Re-query Supabase: local row should reflect FUB's edit (LWW).

- [ ] **Step 4: Manual flow test — kvCORE (only if you have a kvCORE dev account)**

1. Click "Connect kvCORE" on integrations page → complete OAuth
2. Same trigger-cron + verify-DB flow as Step 3

- [ ] **Step 5: Manual flow test — HubSpot**

1. Click "Connect HubSpot" → complete OAuth
2. Same flow

- [ ] **Step 6: Verify Roy's CRM-aware language**

Test cases (each requires connected CRM and voice working):

| User connection | User says | Roy should say |
|---|---|---|
| FUB | "Add a person named Sarah" | "Done. Added Sarah as a person in your FUB transactions." (uses "person") |
| HubSpot | "Add a contact named Sarah" | "Done. Added Sarah as a contact in HubSpot." (uses "contact") |
| kvCORE | "Add a lead named Sarah" | "Done. Added Sarah as a lead in your kvCORE opportunities." (uses "lead") |

- [ ] **Step 7: Verify error handling**

1. Connect FUB with valid key.
2. Manually corrupt key in DB:
   ```sql
   update integrations
     set credentials = '{"api_key": "INVALID"}'::jsonb
     where provider = 'fub';
   ```
3. Trigger cron → expect `{"processed": 0, "errors": 1}`.
4. Re-query `crm_sync_state.consecutive_errors` → should be 1.
5. Repeat 4 more times → at error #5, `integrations.status` should flip to `'error'`.

- [ ] **Step 8: If all checks pass, commit any final fixes and tag**

```bash
git tag v1a-crm-bridge-ready
```

---

## Out of Scope (deferred to separate plans/specs)

- Webhooks (defer to v1.5)
- Delete sync (defer to v1.5)
- Full deal write-back (defer to v2.0)
- Activities pull / read theirs (defer to v1.5)
- Multiple CRMs per org (defer indefinitely)
- Salesforce / BoomTown / Sierra / Real Geeks / Chime / Lofty adapters (v2.x)
- Visual workflow builder (v2.0)
- Field mapping UI (v2.0+)
