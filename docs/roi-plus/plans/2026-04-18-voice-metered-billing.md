# Voice Metered Billing Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship tiered voice plans with metered overage — enforce included-minute caps, track usage via ElevenLabs webhooks, bill overages through Stripe, and surface usage status in the UI.

**Architecture:** Supabase holds session records and rolling usage periods. A guard middleware gates voice session starts. ElevenLabs webhooks reconcile actual billed minutes into our usage buckets. A 5-minute cron reports overages to Stripe's Meter Events API. The UI pulls usage status from a start-session endpoint and renders warning banners.

**Tech Stack:** Next.js 16 App Router, TypeScript, Supabase (Postgres + RLS), Stripe Billing + Meter Events API, @elevenlabs/react SDK, vitest for tests, Vercel cron for scheduled jobs.

**Spec:** See `docs/superpowers/specs/2026-04-18-voice-metered-billing-design.md` for full design.

**Pre-flight checks:**
- Next.js 16 has breaking changes vs training data — before writing code in any task, check `node_modules/next/dist/docs/` for the relevant feature (route handlers, middleware, etc.).
- Stripe account must exist with test mode enabled. API keys in env: `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`.
- ElevenLabs dashboard: webhook URL configured to `https://<app-url>/api/webhooks/elevenlabs/conversation-ended` with HMAC secret in `ELEVENLABS_WEBHOOK_SECRET`.

---

## Prerequisite — Manual Stripe Setup

Before Task 0, log into Stripe Dashboard (test mode) and create:

1. **Products:** "ROI+ Starter", "ROI+ Pro", "ROI+ Power"
2. **Recurring prices** on each product:
   - Starter: $99.00 USD / month → save price ID as `STRIPE_PRICE_STARTER`
   - Pro: $149.00 USD / month → `STRIPE_PRICE_PRO`
   - Power: $299.00 USD / month → `STRIPE_PRICE_POWER`
3. **Meter:** name `voice_overage_minutes`, event_name `voice_overage_minutes`, aggregation `sum` → save as `STRIPE_METER_ID`
4. **Metered prices** linked to the meter — one per tier:
   - Starter overage: $0.20/unit → `STRIPE_METERED_PRICE_STARTER`
   - Pro overage: $0.20/unit → `STRIPE_METERED_PRICE_PRO`
   - Power overage: $0.15/unit → `STRIPE_METERED_PRICE_POWER`
5. **Webhook endpoint:** URL `https://<app-url>/api/webhooks/stripe`, events: `customer.subscription.created`, `customer.subscription.updated`, `customer.subscription.deleted`, `invoice.payment_failed`, `invoice.payment_succeeded`, `customer.subscription.trial_will_end`. Save signing secret as `STRIPE_WEBHOOK_SECRET`.

Add all IDs to `roi-plus/.env.local`:
```
STRIPE_SECRET_KEY=sk_test_...
STRIPE_WEBHOOK_SECRET=whsec_...
STRIPE_PRICE_STARTER=price_...
STRIPE_PRICE_PRO=price_...
STRIPE_PRICE_POWER=price_...
STRIPE_METER_ID=mtr_...
STRIPE_METERED_PRICE_STARTER=price_...
STRIPE_METERED_PRICE_PRO=price_...
STRIPE_METERED_PRICE_POWER=price_...
ELEVENLABS_WEBHOOK_SECRET=<from ElevenLabs dashboard>
```

---

## Task 0: Install Test Framework

**Files:**
- Modify: `roi-plus/package.json`
- Create: `roi-plus/vitest.config.ts`
- Create: `roi-plus/tests/setup.ts`

- [ ] **Step 1: Install vitest + testing library**

Run from `roi-plus/`:
```bash
npm install -D vitest@^2 @vitest/ui @testing-library/react @testing-library/jest-dom jsdom @vitejs/plugin-react
```

- [ ] **Step 2: Add test scripts to package.json**

Edit `roi-plus/package.json` `scripts` section — add:
```json
"test": "vitest run",
"test:watch": "vitest",
"test:ui": "vitest --ui"
```

- [ ] **Step 3: Create vitest.config.ts**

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
    alias: {
      "@": path.resolve(__dirname, "./"),
    },
  },
});
```

- [ ] **Step 4: Create tests/setup.ts**

Create `roi-plus/tests/setup.ts`:
```typescript
import "@testing-library/jest-dom/vitest";
import { vi } from "vitest";

// Stub Next.js server-only import so lib code can be imported in tests
vi.mock("server-only", () => ({}));
```

- [ ] **Step 5: Verify setup**

Run from `roi-plus/`:
```bash
npx vitest run --reporter=verbose
```
Expected: exits 0 with "No test files found" (no tests yet).

- [ ] **Step 6: Commit**

```bash
git add roi-plus/package.json roi-plus/package-lock.json roi-plus/vitest.config.ts roi-plus/tests/setup.ts
git commit -m "test: add vitest + testing-library setup"
```

---

## Task 1: Database Migration

**Files:**
- Create: `roi-plus/supabase/migrations/00008_billing_voice.sql`

- [ ] **Step 1: Write the migration file**

Create `roi-plus/supabase/migrations/00008_billing_voice.sql`:
```sql
-- ============================================================
-- MIGRATION 00008 — Voice Metered Billing
-- Adds voice session tracking, rolling usage periods, overage
-- event queue, and billing account linkage to Stripe.
-- ============================================================

-- ------------------------------------------------------------
-- EXPAND subscription_tier ENUM VALUES
-- ------------------------------------------------------------
-- Drop existing check constraint, add new one covering new tiers,
-- migrate old values: team -> power, elite -> power.
alter table public.users drop constraint if exists users_subscription_tier_check;

update public.users set subscription_tier = 'power' where subscription_tier in ('team', 'elite');
update public.users set subscription_tier = 'pro' where subscription_tier not in ('starter', 'pro', 'power');

alter table public.users
  add constraint users_subscription_tier_check
  check (subscription_tier in ('starter', 'pro', 'power'));

-- ------------------------------------------------------------
-- VOICE SESSIONS
-- ------------------------------------------------------------
create table public.voice_sessions (
  id                          uuid primary key default uuid_generate_v4(),
  user_id                     uuid not null references public.users(id) on delete cascade,
  organization_id             uuid not null references public.organizations(id) on delete cascade,
  agent_type                  text not null check (agent_type in ('jarvis', 'roleplay')),
  elevenlabs_conversation_id  text unique,
  started_at                  timestamptz not null default now(),
  ended_at                    timestamptz,
  duration_seconds            int,
  billed_minutes              numeric(8,2),
  status                      text not null default 'active'
                               check (status in ('active', 'completed', 'failed', 'orphaned')),
  metadata                    jsonb default '{}',
  created_at                  timestamptz not null default now()
);

create index idx_voice_sessions_user_period on public.voice_sessions(user_id, started_at desc);
create index idx_voice_sessions_elevenlabs_id on public.voice_sessions(elevenlabs_conversation_id);
create index idx_voice_sessions_active on public.voice_sessions(status) where status = 'active';

-- ------------------------------------------------------------
-- VOICE USAGE PERIODS
-- ------------------------------------------------------------
create table public.voice_usage_periods (
  id                     uuid primary key default uuid_generate_v4(),
  user_id                uuid not null references public.users(id) on delete cascade,
  period_start           date not null,
  period_end             date not null,
  included_minutes       int not null,
  used_minutes           numeric(10,2) not null default 0,
  overage_minutes        numeric(10,2) not null default 0,
  plan_tier_snapshot     text not null check (plan_tier_snapshot in ('starter', 'pro', 'power')),
  overage_rate_snapshot  numeric(6,4) not null,
  created_at             timestamptz not null default now(),
  updated_at             timestamptz not null default now(),
  unique(user_id, period_start)
);

create index idx_voice_usage_user_current on public.voice_usage_periods(user_id, period_end desc);

-- ------------------------------------------------------------
-- VOICE OVERAGE EVENTS
-- ------------------------------------------------------------
create table public.voice_overage_events (
  id                      uuid primary key default uuid_generate_v4(),
  user_id                 uuid not null references public.users(id) on delete cascade,
  voice_session_id        uuid not null references public.voice_sessions(id) on delete cascade,
  usage_period_id         uuid not null references public.voice_usage_periods(id) on delete cascade,
  minutes                 numeric(8,2) not null,
  unit_amount_cents       int not null,
  stripe_usage_record_id  text,
  status                  text not null default 'pending'
                           check (status in ('pending', 'reported', 'failed', 'skipped')),
  retry_count             int not null default 0,
  last_error              text,
  reported_at             timestamptz,
  created_at              timestamptz not null default now()
);

create index idx_voice_overage_pending on public.voice_overage_events(status, created_at)
  where status = 'pending';
create index idx_voice_overage_user on public.voice_overage_events(user_id, created_at desc);

-- ------------------------------------------------------------
-- BILLING ACCOUNTS
-- ------------------------------------------------------------
create table public.billing_accounts (
  user_id                            uuid primary key references public.users(id) on delete cascade,
  stripe_customer_id                 text unique,
  stripe_subscription_id             text unique,
  stripe_base_price_id               text,
  stripe_meter_subscription_item_id  text,
  plan_tier                          text not null default 'pro'
                                      check (plan_tier in ('starter', 'pro', 'power')),
  status                             text not null default 'trialing'
                                      check (status in ('active', 'past_due', 'canceled', 'trialing', 'incomplete')),
  current_period_start               timestamptz,
  current_period_end                 timestamptz,
  cancel_at_period_end               boolean not null default false,
  trial_ends_at                      timestamptz,
  created_at                         timestamptz not null default now(),
  updated_at                         timestamptz not null default now()
);

create index idx_billing_stripe_customer on public.billing_accounts(stripe_customer_id);
create index idx_billing_period_end on public.billing_accounts(current_period_end);

-- ------------------------------------------------------------
-- STRIPE EVENTS DEDUPE
-- ------------------------------------------------------------
create table public.stripe_events (
  event_id      text primary key,
  event_type    text not null,
  processed_at  timestamptz not null default now()
);

-- ------------------------------------------------------------
-- RLS
-- ------------------------------------------------------------
alter table public.voice_sessions enable row level security;
alter table public.voice_usage_periods enable row level security;
alter table public.voice_overage_events enable row level security;
alter table public.billing_accounts enable row level security;
alter table public.stripe_events enable row level security;

create policy "voice_sessions_self_read" on public.voice_sessions
  for select using (user_id = auth.uid());

create policy "voice_usage_self_read" on public.voice_usage_periods
  for select using (user_id = auth.uid());

create policy "voice_overage_self_read" on public.voice_overage_events
  for select using (user_id = auth.uid());

create policy "billing_self_read" on public.billing_accounts
  for select using (user_id = auth.uid());

-- No policies on stripe_events; service role only.

-- ------------------------------------------------------------
-- UPDATED_AT TRIGGERS
-- ------------------------------------------------------------
create trigger set_updated_at before update on public.voice_usage_periods
  for each row execute function public.update_updated_at();
create trigger set_updated_at before update on public.billing_accounts
  for each row execute function public.update_updated_at();
```

- [ ] **Step 2: Apply migration locally**

Run from `roi-plus/`:
```bash
npx supabase db reset
```
Expected: all migrations run cleanly through 00008.

- [ ] **Step 3: Verify tables exist**

```bash
npx supabase db diff --linked
```
Expected: "No schema changes found" (remote still matches baseline; local now has new tables).

- [ ] **Step 4: Commit**

```bash
git add roi-plus/supabase/migrations/00008_billing_voice.sql
git commit -m "feat(db): add voice sessions, usage periods, overage events, billing accounts"
```

---

## Task 2: Plan Constants and Shared Types

**Files:**
- Create: `roi-plus/lib/billing/plans.ts`
- Create: `roi-plus/lib/billing/types.ts`

- [ ] **Step 1: Create plans.ts with tier configuration**

Create `roi-plus/lib/billing/plans.ts`:
```typescript
export type PlanTier = "starter" | "pro" | "power";

export interface PlanConfig {
  tier: PlanTier;
  displayName: string;
  basePriceCents: number;
  includedMinutes: number;
  overageRateCents: number;
  stripeBasePriceEnvKey: string;
  stripeMeteredPriceEnvKey: string;
}

export const PLANS: Record<PlanTier, PlanConfig> = {
  starter: {
    tier: "starter",
    displayName: "Starter",
    basePriceCents: 9900,
    includedMinutes: 180,
    overageRateCents: 20,
    stripeBasePriceEnvKey: "STRIPE_PRICE_STARTER",
    stripeMeteredPriceEnvKey: "STRIPE_METERED_PRICE_STARTER",
  },
  pro: {
    tier: "pro",
    displayName: "Pro",
    basePriceCents: 14900,
    includedMinutes: 360,
    overageRateCents: 20,
    stripeBasePriceEnvKey: "STRIPE_PRICE_PRO",
    stripeMeteredPriceEnvKey: "STRIPE_METERED_PRICE_PRO",
  },
  power: {
    tier: "power",
    displayName: "Power",
    basePriceCents: 29900,
    includedMinutes: 1200,
    overageRateCents: 15,
    stripeBasePriceEnvKey: "STRIPE_PRICE_POWER",
    stripeMeteredPriceEnvKey: "STRIPE_METERED_PRICE_POWER",
  },
};

export function getPlan(tier: PlanTier): PlanConfig {
  return PLANS[tier];
}

// Hard ceiling = 10x included minutes
export function getHardLimit(tier: PlanTier): number {
  return PLANS[tier].includedMinutes * 10;
}
```

- [ ] **Step 2: Create shared billing types**

Create `roi-plus/lib/billing/types.ts`:
```typescript
import type { PlanTier } from "./plans";

export type GuardReason =
  | "past_due"
  | "canceled"
  | "hard_limit"
  | "no_subscription";

export type GuardWarning = "approaching_limit" | "in_overage";

export interface GuardResult {
  allowed: boolean;
  reason?: GuardReason;
  warning?: GuardWarning;
  remainingMinutes: number;
  includedMinutes: number;
  usedMinutes: number;
  overageRateCents: number;
  planTier: PlanTier;
}

export interface BillingAccount {
  user_id: string;
  stripe_customer_id: string | null;
  stripe_subscription_id: string | null;
  stripe_meter_subscription_item_id: string | null;
  plan_tier: PlanTier;
  status: "active" | "past_due" | "canceled" | "trialing" | "incomplete";
  current_period_start: string | null;
  current_period_end: string | null;
  cancel_at_period_end: boolean;
  trial_ends_at: string | null;
}

export interface VoiceUsagePeriod {
  id: string;
  user_id: string;
  period_start: string;
  period_end: string;
  included_minutes: number;
  used_minutes: number;
  overage_minutes: number;
  plan_tier_snapshot: PlanTier;
  overage_rate_snapshot: number;
}
```

- [ ] **Step 3: Commit**

```bash
git add roi-plus/lib/billing/plans.ts roi-plus/lib/billing/types.ts
git commit -m "feat(billing): add plan config and shared types"
```

---

## Task 3: Voice Guard Middleware (TDD)

**Files:**
- Create: `roi-plus/lib/billing/voice-guard.ts`
- Create: `roi-plus/tests/lib/billing/voice-guard.test.ts`

- [ ] **Step 1: Write failing tests**

Create `roi-plus/tests/lib/billing/voice-guard.test.ts`:
```typescript
import { describe, it, expect } from "vitest";
import { guardVoiceSessionStart } from "@/lib/billing/voice-guard";

const baseAccount = {
  user_id: "u1",
  stripe_customer_id: "cus_1",
  stripe_subscription_id: "sub_1",
  stripe_meter_subscription_item_id: "si_1",
  plan_tier: "pro" as const,
  status: "active" as const,
  current_period_start: "2026-04-01T00:00:00Z",
  current_period_end: "2026-05-01T00:00:00Z",
  cancel_at_period_end: false,
  trial_ends_at: null,
};

const basePeriod = {
  id: "p1",
  user_id: "u1",
  period_start: "2026-04-01",
  period_end: "2026-05-01",
  included_minutes: 360,
  used_minutes: 0,
  overage_minutes: 0,
  plan_tier_snapshot: "pro" as const,
  overage_rate_snapshot: 0.2,
};

describe("guardVoiceSessionStart", () => {
  it("blocks with no_subscription when billing account missing", async () => {
    const r = await guardVoiceSessionStart("u1", { billingAccount: null, currentPeriod: null });
    expect(r.allowed).toBe(false);
    expect(r.reason).toBe("no_subscription");
  });

  it("blocks past_due", async () => {
    const r = await guardVoiceSessionStart("u1", {
      billingAccount: { ...baseAccount, status: "past_due" },
      currentPeriod: null,
    });
    expect(r.allowed).toBe(false);
    expect(r.reason).toBe("past_due");
  });

  it("blocks canceled", async () => {
    const r = await guardVoiceSessionStart("u1", {
      billingAccount: { ...baseAccount, status: "canceled" },
      currentPeriod: null,
    });
    expect(r.allowed).toBe(false);
    expect(r.reason).toBe("canceled");
  });

  it("allows without warning when usage < 80%", async () => {
    const r = await guardVoiceSessionStart("u1", {
      billingAccount: baseAccount,
      currentPeriod: { ...basePeriod, used_minutes: 100 },
    });
    expect(r.allowed).toBe(true);
    expect(r.warning).toBeUndefined();
    expect(r.remainingMinutes).toBe(260);
  });

  it("warns approaching_limit at 80-99%", async () => {
    const r = await guardVoiceSessionStart("u1", {
      billingAccount: baseAccount,
      currentPeriod: { ...basePeriod, used_minutes: 300 },
    });
    expect(r.allowed).toBe(true);
    expect(r.warning).toBe("approaching_limit");
  });

  it("warns in_overage at 100%+", async () => {
    const r = await guardVoiceSessionStart("u1", {
      billingAccount: baseAccount,
      currentPeriod: { ...basePeriod, used_minutes: 500, overage_minutes: 140 },
    });
    expect(r.allowed).toBe(true);
    expect(r.warning).toBe("in_overage");
  });

  it("blocks hard_limit at 10x included", async () => {
    const r = await guardVoiceSessionStart("u1", {
      billingAccount: baseAccount,
      currentPeriod: { ...basePeriod, used_minutes: 3600, overage_minutes: 3240 },
    });
    expect(r.allowed).toBe(false);
    expect(r.reason).toBe("hard_limit");
  });
});
```

- [ ] **Step 2: Run to verify it fails**

Run: `npx vitest run tests/lib/billing/voice-guard.test.ts`
Expected: FAIL — module not found.

- [ ] **Step 3: Implement the guard**

Create `roi-plus/lib/billing/voice-guard.ts`:
```typescript
import type { BillingAccount, GuardResult, VoiceUsagePeriod } from "./types";
import { PLANS, getHardLimit, type PlanTier } from "./plans";

interface GuardInput {
  billingAccount: BillingAccount | null;
  currentPeriod: VoiceUsagePeriod | null;
}

export async function guardVoiceSessionStart(
  _userId: string,
  input: GuardInput,
): Promise<GuardResult> {
  const { billingAccount, currentPeriod } = input;

  if (!billingAccount) {
    return emptyResult("no_subscription", "pro");
  }

  if (billingAccount.status === "canceled") {
    return emptyResult("canceled", billingAccount.plan_tier);
  }

  if (billingAccount.status === "past_due" || billingAccount.status === "incomplete") {
    return emptyResult("past_due", billingAccount.plan_tier);
  }

  if (!currentPeriod) {
    const plan = PLANS[billingAccount.plan_tier];
    return {
      allowed: true,
      remainingMinutes: plan.includedMinutes,
      includedMinutes: plan.includedMinutes,
      usedMinutes: 0,
      overageRateCents: plan.overageRateCents,
      planTier: billingAccount.plan_tier,
    };
  }

  const planTier: PlanTier = currentPeriod.plan_tier_snapshot;
  const used = Number(currentPeriod.used_minutes);
  const included = currentPeriod.included_minutes;
  const hardLimit = getHardLimit(planTier);
  const overageRateCents = Math.round(Number(currentPeriod.overage_rate_snapshot) * 100);

  if (used >= hardLimit) {
    return {
      allowed: false,
      reason: "hard_limit",
      remainingMinutes: 0,
      includedMinutes: included,
      usedMinutes: used,
      overageRateCents,
      planTier,
    };
  }

  let warning: GuardResult["warning"];
  if (used >= included) warning = "in_overage";
  else if (used >= 0.8 * included) warning = "approaching_limit";

  return {
    allowed: true,
    warning,
    remainingMinutes: Math.max(0, included - used),
    includedMinutes: included,
    usedMinutes: used,
    overageRateCents,
    planTier,
  };
}

function emptyResult(reason: GuardResult["reason"], planTier: PlanTier): GuardResult {
  return {
    allowed: false,
    reason,
    remainingMinutes: 0,
    includedMinutes: 0,
    usedMinutes: 0,
    overageRateCents: 0,
    planTier,
  };
}
```

- [ ] **Step 4: Run tests**

Run: `npx vitest run tests/lib/billing/voice-guard.test.ts`
Expected: all 7 PASS.

- [ ] **Step 5: Commit**

```bash
git add roi-plus/lib/billing/voice-guard.ts roi-plus/tests/lib/billing/voice-guard.test.ts
git commit -m "feat(billing): add voice session start guard with tests"
```

---

## Task 4: Usage Recorder — Pure Core (TDD)

**Files:**
- Create: `roi-plus/lib/billing/voice-usage-recorder.ts`
- Create: `roi-plus/tests/lib/billing/voice-usage-recorder.test.ts`

- [ ] **Step 1: Write failing tests**

Create `roi-plus/tests/lib/billing/voice-usage-recorder.test.ts`:
```typescript
import { describe, it, expect } from "vitest";
import { computeUsageUpdate } from "@/lib/billing/voice-usage-recorder";

describe("computeUsageUpdate", () => {
  it("no overage when within included", () => {
    const r = computeUsageUpdate({
      priorUsed: 100,
      priorOverage: 0,
      included: 360,
      addMinutes: 20,
      overageRateCents: 20,
    });
    expect(r.newUsed).toBe(120);
    expect(r.overageDelta).toBe(0);
    expect(r.overageAmountCents).toBe(0);
  });

  it("partial overage when crossing boundary", () => {
    const r = computeUsageUpdate({
      priorUsed: 350,
      priorOverage: 0,
      included: 360,
      addMinutes: 20,
      overageRateCents: 20,
    });
    expect(r.newOverage).toBe(10);
    expect(r.overageDelta).toBe(10);
    expect(r.overageAmountCents).toBe(200);
  });

  it("full overage when already past", () => {
    const r = computeUsageUpdate({
      priorUsed: 400,
      priorOverage: 40,
      included: 360,
      addMinutes: 15,
      overageRateCents: 20,
    });
    expect(r.overageDelta).toBe(15);
    expect(r.overageAmountCents).toBe(300);
  });

  it("Power tier 15 cent rate", () => {
    const r = computeUsageUpdate({
      priorUsed: 1200,
      priorOverage: 0,
      included: 1200,
      addMinutes: 30,
      overageRateCents: 15,
    });
    expect(r.overageAmountCents).toBe(450);
  });
});
```

- [ ] **Step 2: Verify it fails**

Run: `npx vitest run tests/lib/billing/voice-usage-recorder.test.ts`
Expected: FAIL.

- [ ] **Step 3: Implement pure core**

Create `roi-plus/lib/billing/voice-usage-recorder.ts`:
```typescript
interface UsageUpdateInput {
  priorUsed: number;
  priorOverage: number;
  included: number;
  addMinutes: number;
  overageRateCents: number;
}

export interface UsageUpdateResult {
  newUsed: number;
  newOverage: number;
  overageDelta: number;
  overageAmountCents: number;
}

function round2(n: number): number {
  return Math.round(n * 100) / 100;
}

export function computeUsageUpdate(input: UsageUpdateInput): UsageUpdateResult {
  const { priorUsed, priorOverage, included, addMinutes, overageRateCents } = input;
  const newUsed = round2(priorUsed + addMinutes);
  const newOverage = round2(Math.max(0, newUsed - included));
  const overageDelta = round2(newOverage - priorOverage);
  const overageAmountCents = Math.round(overageDelta * overageRateCents);
  return { newUsed, newOverage, overageDelta, overageAmountCents };
}
```

- [ ] **Step 4: Run tests**

Expected: 4 PASS.

- [ ] **Step 5: Commit**

```bash
git add roi-plus/lib/billing/voice-usage-recorder.ts roi-plus/tests/lib/billing/voice-usage-recorder.test.ts
git commit -m "feat(billing): add pure usage update function with tests"
```

---

## Task 5: Supabase Service Client Helper

**Files:**
- Create: `roi-plus/lib/supabase/service.ts`

- [ ] **Step 1: Check Next.js 16 server-only conventions**

Read `roi-plus/node_modules/next/dist/docs/`  for any API changes in route handlers / server-side imports before writing. Specifically check how `server-only` is used in v16.

- [ ] **Step 2: Implement service client**

Create `roi-plus/lib/supabase/service.ts`:
```typescript
import "server-only";
import { createClient } from "@supabase/supabase-js";

/**
 * Supabase service-role client. Bypasses RLS. Use ONLY in API routes,
 * webhooks, and cron jobs — never in client components or pages.
 */
export function serviceClient() {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.SUPABASE_SERVICE_ROLE_KEY;
  if (!url || !key) {
    throw new Error("Supabase service client: missing env vars");
  }
  return createClient(url, key, {
    auth: { persistSession: false, autoRefreshToken: false },
  });
}
```

- [ ] **Step 3: Commit**

```bash
git add roi-plus/lib/supabase/service.ts
git commit -m "feat(supabase): add service role client helper"
```

---

## Task 6: Session Start API Route

**Files:**
- Create: `roi-plus/app/api/voice/session/start/route.ts`
- Create: `roi-plus/lib/billing/voice-session-service.ts`

- [ ] **Step 1: Implement session service (wraps guard + DB insert)**

Create `roi-plus/lib/billing/voice-session-service.ts`:
```typescript
import "server-only";
import { serviceClient } from "@/lib/supabase/service";
import { guardVoiceSessionStart } from "./voice-guard";
import { PLANS } from "./plans";
import type { GuardResult } from "./types";

export interface StartSessionArgs {
  userId: string;
  organizationId: string;
  agentType: "jarvis" | "roleplay";
  metadata?: Record<string, unknown>;
}

export interface StartSessionResult extends GuardResult {
  sessionId: string | null;
}

export async function startVoiceSession(args: StartSessionArgs): Promise<StartSessionResult> {
  const supabase = serviceClient();

  // Load billing account
  const { data: billing } = await supabase
    .from("billing_accounts")
    .select("*")
    .eq("user_id", args.userId)
    .maybeSingle();

  // Load current period
  const { data: period } = await supabase
    .from("voice_usage_periods")
    .select("*")
    .eq("user_id", args.userId)
    .order("period_end", { ascending: false })
    .limit(1)
    .maybeSingle();

  const guard = await guardVoiceSessionStart(args.userId, {
    billingAccount: billing as never,
    currentPeriod: period as never,
  });

  if (!guard.allowed) {
    return { ...guard, sessionId: null };
  }

  // Ensure a current period row exists (create if missing)
  let periodId = period?.id as string | undefined;
  if (!periodId && billing) {
    const plan = PLANS[billing.plan_tier as keyof typeof PLANS];
    const { data: inserted } = await supabase
      .from("voice_usage_periods")
      .insert({
        user_id: args.userId,
        period_start: billing.current_period_start ?? new Date().toISOString().slice(0, 10),
        period_end: billing.current_period_end ?? new Date().toISOString().slice(0, 10),
        included_minutes: plan.includedMinutes,
        plan_tier_snapshot: plan.tier,
        overage_rate_snapshot: plan.overageRateCents / 100,
      })
      .select()
      .single();
    periodId = inserted?.id;
  }

  // Insert active voice_sessions row
  const { data: session } = await supabase
    .from("voice_sessions")
    .insert({
      user_id: args.userId,
      organization_id: args.organizationId,
      agent_type: args.agentType,
      status: "active",
      metadata: args.metadata ?? {},
    })
    .select()
    .single();

  return { ...guard, sessionId: session?.id ?? null };
}
```

- [ ] **Step 2: Implement route handler**

Create `roi-plus/app/api/voice/session/start/route.ts`:
```typescript
import { NextRequest, NextResponse } from "next/server";
import { createClient } from "@/lib/supabase/server";
import { startVoiceSession } from "@/lib/billing/voice-session-service";

export async function POST(req: NextRequest) {
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();

  if (!user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const body = await req.json().catch(() => ({}));
  const agentType = body.agent_type as "jarvis" | "roleplay" | undefined;
  if (agentType !== "jarvis" && agentType !== "roleplay") {
    return NextResponse.json({ error: "Invalid agent_type" }, { status: 400 });
  }

  // Load user's organization_id
  const { data: profile } = await supabase
    .from("users")
    .select("organization_id")
    .eq("id", user.id)
    .single();

  if (!profile?.organization_id) {
    return NextResponse.json({ error: "No organization" }, { status: 400 });
  }

  const result = await startVoiceSession({
    userId: user.id,
    organizationId: profile.organization_id,
    agentType,
    metadata: body.metadata ?? {},
  });

  if (!result.allowed) {
    const status = result.reason === "hard_limit" ? 402 : result.reason === "past_due" ? 402 : 403;
    return NextResponse.json(result, { status });
  }

  return NextResponse.json(result);
}
```

- [ ] **Step 3: Commit**

```bash
git add roi-plus/app/api/voice/session/start/route.ts roi-plus/lib/billing/voice-session-service.ts
git commit -m "feat(api): add voice session start endpoint"
```

---

## Task 7: ElevenLabs Webhook — conversation-ended

**Files:**
- Create: `roi-plus/app/api/webhooks/elevenlabs/conversation-ended/route.ts`
- Create: `roi-plus/lib/billing/elevenlabs-webhook.ts`
- Create: `roi-plus/tests/lib/billing/elevenlabs-webhook.test.ts`

- [ ] **Step 1: Write failing test for HMAC validation**

Create `roi-plus/tests/lib/billing/elevenlabs-webhook.test.ts`:
```typescript
import { describe, it, expect } from "vitest";
import crypto from "node:crypto";
import { verifyElevenLabsSignature } from "@/lib/billing/elevenlabs-webhook";

function sign(body: string, secret: string): string {
  return crypto.createHmac("sha256", secret).update(body).digest("hex");
}

describe("verifyElevenLabsSignature", () => {
  const secret = "test_secret";

  it("accepts valid signature", () => {
    const body = '{"foo":"bar"}';
    const sig = sign(body, secret);
    expect(verifyElevenLabsSignature(body, sig, secret)).toBe(true);
  });

  it("rejects tampered body", () => {
    const body = '{"foo":"bar"}';
    const sig = sign(body, secret);
    expect(verifyElevenLabsSignature('{"foo":"baz"}', sig, secret)).toBe(false);
  });

  it("rejects wrong secret", () => {
    const body = '{"foo":"bar"}';
    const sig = sign(body, "wrong_secret");
    expect(verifyElevenLabsSignature(body, sig, secret)).toBe(false);
  });
});
```

- [ ] **Step 2: Verify it fails**

Run: `npx vitest run tests/lib/billing/elevenlabs-webhook.test.ts`
Expected: FAIL.

- [ ] **Step 3: Implement webhook helper**

Create `roi-plus/lib/billing/elevenlabs-webhook.ts`:
```typescript
import "server-only";
import crypto from "node:crypto";
import { serviceClient } from "@/lib/supabase/service";
import { computeUsageUpdate } from "./voice-usage-recorder";
import { PLANS } from "./plans";

export function verifyElevenLabsSignature(
  rawBody: string,
  signature: string,
  secret: string,
): boolean {
  const expected = crypto.createHmac("sha256", secret).update(rawBody).digest("hex");
  if (expected.length !== signature.length) return false;
  try {
    return crypto.timingSafeEqual(Buffer.from(expected), Buffer.from(signature));
  } catch {
    return false;
  }
}

export interface ConversationEndedPayload {
  conversation_id: string;
  duration_seconds: number;
  user_id?: string;
  ended_at?: string;
}

export async function handleConversationEnded(payload: ConversationEndedPayload): Promise<void> {
  const supabase = serviceClient();
  const billedMinutes = Math.ceil(payload.duration_seconds / 60);

  // Find voice session by elevenlabs_conversation_id (or by user if absent)
  const { data: existing } = await supabase
    .from("voice_sessions")
    .select("*")
    .eq("elevenlabs_conversation_id", payload.conversation_id)
    .maybeSingle();

  let sessionId = existing?.id as string | undefined;
  let userId = existing?.user_id as string | undefined;

  if (!existing && payload.user_id) {
    // Race: webhook fired before our session-start response persisted
    const { data: fallback } = await supabase
      .from("voice_sessions")
      .select("*")
      .eq("user_id", payload.user_id)
      .eq("status", "active")
      .order("started_at", { ascending: false })
      .limit(1)
      .maybeSingle();
    sessionId = fallback?.id;
    userId = fallback?.user_id;
  }

  if (!sessionId || !userId) return;

  // Finalize session
  await supabase
    .from("voice_sessions")
    .update({
      elevenlabs_conversation_id: payload.conversation_id,
      ended_at: payload.ended_at ?? new Date().toISOString(),
      duration_seconds: payload.duration_seconds,
      billed_minutes: billedMinutes,
      status: "completed",
    })
    .eq("id", sessionId);

  // Find current period
  const { data: period } = await supabase
    .from("voice_usage_periods")
    .select("*")
    .eq("user_id", userId)
    .order("period_end", { ascending: false })
    .limit(1)
    .maybeSingle();

  if (!period) return;

  const update = computeUsageUpdate({
    priorUsed: Number(period.used_minutes),
    priorOverage: Number(period.overage_minutes),
    included: period.included_minutes,
    addMinutes: billedMinutes,
    overageRateCents: Math.round(Number(period.overage_rate_snapshot) * 100),
  });

  await supabase
    .from("voice_usage_periods")
    .update({ used_minutes: update.newUsed, overage_minutes: update.newOverage })
    .eq("id", period.id);

  await supabase.from("voice_overage_events").insert({
    user_id: userId,
    voice_session_id: sessionId,
    usage_period_id: period.id,
    minutes: update.overageDelta,
    unit_amount_cents: update.overageAmountCents,
    status: update.overageDelta > 0 ? "pending" : "skipped",
  });
}
```

- [ ] **Step 4: Run tests**

Expected: 3 PASS.

- [ ] **Step 5: Implement route handler**

Create `roi-plus/app/api/webhooks/elevenlabs/conversation-ended/route.ts`:
```typescript
import { NextRequest, NextResponse } from "next/server";
import {
  verifyElevenLabsSignature,
  handleConversationEnded,
  type ConversationEndedPayload,
} from "@/lib/billing/elevenlabs-webhook";

export async function POST(req: NextRequest) {
  const secret = process.env.ELEVENLABS_WEBHOOK_SECRET;
  if (!secret) return NextResponse.json({ error: "Not configured" }, { status: 500 });

  const signature = req.headers.get("x-elevenlabs-signature") ?? "";
  const rawBody = await req.text();

  if (!verifyElevenLabsSignature(rawBody, signature, secret)) {
    return NextResponse.json({ error: "Invalid signature" }, { status: 401 });
  }

  const payload = JSON.parse(rawBody) as ConversationEndedPayload;

  // Fire and forget — but await so errors surface; webhook retries on non-2xx
  try {
    await handleConversationEnded(payload);
  } catch (err) {
    console.error("ElevenLabs webhook processing error", err);
    // Return 200 anyway so ElevenLabs doesn't retry indefinitely; cron reconciles
  }

  return NextResponse.json({ ok: true });
}
```

- [ ] **Step 6: Commit**

```bash
git add roi-plus/app/api/webhooks/elevenlabs/conversation-ended/route.ts roi-plus/lib/billing/elevenlabs-webhook.ts roi-plus/tests/lib/billing/elevenlabs-webhook.test.ts
git commit -m "feat(webhooks): add ElevenLabs conversation-ended handler"
```

---

## Task 8: Stripe Webhook Handler

**Files:**
- Create: `roi-plus/app/api/webhooks/stripe/route.ts`
- Create: `roi-plus/lib/billing/stripe-webhook.ts`

- [ ] **Step 1: Install Stripe SDK**

Run from `roi-plus/`:
```bash
npm install stripe@^17
```

- [ ] **Step 2: Implement Stripe client + handler**

Create `roi-plus/lib/billing/stripe-webhook.ts`:
```typescript
import "server-only";
import Stripe from "stripe";
import type { PlanTier } from "./plans";
import { serviceClient } from "@/lib/supabase/service";

export function stripeClient(): Stripe {
  const key = process.env.STRIPE_SECRET_KEY;
  if (!key) throw new Error("STRIPE_SECRET_KEY missing");
  return new Stripe(key, { apiVersion: "2025-02-24.acacia" });
}

function planTierFromPriceId(priceId: string | null): PlanTier {
  if (!priceId) return "pro";
  if (priceId === process.env.STRIPE_PRICE_STARTER) return "starter";
  if (priceId === process.env.STRIPE_PRICE_POWER) return "power";
  return "pro";
}

export async function handleStripeEvent(event: Stripe.Event): Promise<void> {
  const supabase = serviceClient();

  // Idempotency
  const { data: prior } = await supabase
    .from("stripe_events")
    .select("event_id")
    .eq("event_id", event.id)
    .maybeSingle();
  if (prior) return;

  switch (event.type) {
    case "customer.subscription.created":
    case "customer.subscription.updated": {
      const sub = event.data.object as Stripe.Subscription;
      const basePriceId = sub.items.data.find(
        (i) => !(i.price.recurring as { usage_type?: string } | null)?.usage_type ||
          (i.price.recurring as { usage_type?: string } | null)?.usage_type === "licensed",
      )?.price.id ?? null;
      const meterItem = sub.items.data.find(
        (i) => (i.price.recurring as { usage_type?: string } | null)?.usage_type === "metered",
      );

      const tier = planTierFromPriceId(basePriceId);
      const userId = (sub.metadata.user_id as string) ?? null;
      if (!userId) return;

      await supabase.from("billing_accounts").upsert({
        user_id: userId,
        stripe_customer_id: sub.customer as string,
        stripe_subscription_id: sub.id,
        stripe_base_price_id: basePriceId,
        stripe_meter_subscription_item_id: meterItem?.id ?? null,
        plan_tier: tier,
        status: sub.status as "active" | "past_due" | "canceled" | "trialing" | "incomplete",
        current_period_start: new Date(sub.current_period_start * 1000).toISOString(),
        current_period_end: new Date(sub.current_period_end * 1000).toISOString(),
        cancel_at_period_end: sub.cancel_at_period_end,
        trial_ends_at: sub.trial_end ? new Date(sub.trial_end * 1000).toISOString() : null,
      });
      break;
    }
    case "customer.subscription.deleted": {
      const sub = event.data.object as Stripe.Subscription;
      await supabase
        .from("billing_accounts")
        .update({ status: "canceled" })
        .eq("stripe_subscription_id", sub.id);
      break;
    }
    case "invoice.payment_failed": {
      const inv = event.data.object as Stripe.Invoice;
      if (inv.subscription) {
        await supabase
          .from("billing_accounts")
          .update({ status: "past_due" })
          .eq("stripe_subscription_id", inv.subscription as string);
      }
      break;
    }
    case "invoice.payment_succeeded": {
      const inv = event.data.object as Stripe.Invoice;
      if (inv.subscription) {
        await supabase
          .from("billing_accounts")
          .update({ status: "active" })
          .eq("stripe_subscription_id", inv.subscription as string);
      }
      break;
    }
  }

  await supabase
    .from("stripe_events")
    .insert({ event_id: event.id, event_type: event.type });
}
```

- [ ] **Step 3: Implement route handler**

Create `roi-plus/app/api/webhooks/stripe/route.ts`:
```typescript
import { NextRequest, NextResponse } from "next/server";
import { stripeClient, handleStripeEvent } from "@/lib/billing/stripe-webhook";

export const runtime = "nodejs";

export async function POST(req: NextRequest) {
  const sig = req.headers.get("stripe-signature") ?? "";
  const secret = process.env.STRIPE_WEBHOOK_SECRET;
  if (!secret) return NextResponse.json({ error: "Not configured" }, { status: 500 });

  const body = await req.text();
  const stripe = stripeClient();

  let event;
  try {
    event = stripe.webhooks.constructEvent(body, sig, secret);
  } catch (err) {
    return NextResponse.json({ error: "Invalid signature" }, { status: 400 });
  }

  try {
    await handleStripeEvent(event);
  } catch (err) {
    console.error("Stripe webhook error", err);
    return NextResponse.json({ error: "Processing error" }, { status: 500 });
  }

  return NextResponse.json({ received: true });
}
```

- [ ] **Step 4: Commit**

```bash
git add roi-plus/app/api/webhooks/stripe/route.ts roi-plus/lib/billing/stripe-webhook.ts roi-plus/package.json roi-plus/package-lock.json
git commit -m "feat(webhooks): add Stripe billing sync handler"
```

---

## Task 9: Overage Reporter Cron

**Files:**
- Create: `roi-plus/app/api/cron/report-overages/route.ts`
- Modify: `roi-plus/vercel.json` (create if missing)

- [ ] **Step 1: Implement cron handler**

Create `roi-plus/app/api/cron/report-overages/route.ts`:
```typescript
import { NextRequest, NextResponse } from "next/server";
import { serviceClient } from "@/lib/supabase/service";
import { stripeClient } from "@/lib/billing/stripe-webhook";

export const runtime = "nodejs";
export const maxDuration = 60;

export async function GET(req: NextRequest) {
  // Vercel cron protection
  if (req.headers.get("authorization") !== `Bearer ${process.env.CRON_SECRET}`) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const supabase = serviceClient();
  const stripe = stripeClient();

  const { data: events } = await supabase
    .from("voice_overage_events")
    .select("*, billing_accounts:user_id(stripe_customer_id)")
    .eq("status", "pending")
    .lt("retry_count", 5)
    .order("created_at", { ascending: true })
    .limit(100);

  if (!events || events.length === 0) {
    return NextResponse.json({ processed: 0 });
  }

  let reported = 0;
  let failed = 0;

  for (const evt of events) {
    const customerId = (evt as { billing_accounts: { stripe_customer_id: string } | null })
      .billing_accounts?.stripe_customer_id;
    if (!customerId) {
      await supabase
        .from("voice_overage_events")
        .update({ status: "failed", last_error: "No stripe_customer_id" })
        .eq("id", evt.id);
      failed++;
      continue;
    }

    try {
      const meterEvent = await stripe.billing.meterEvents.create({
        event_name: "voice_overage_minutes",
        payload: {
          stripe_customer_id: customerId,
          value: String(evt.minutes),
        },
        identifier: evt.id,
      });

      await supabase
        .from("voice_overage_events")
        .update({
          status: "reported",
          stripe_usage_record_id: meterEvent.identifier,
          reported_at: new Date().toISOString(),
        })
        .eq("id", evt.id);
      reported++;
    } catch (err) {
      const msg = err instanceof Error ? err.message : "unknown error";
      await supabase
        .from("voice_overage_events")
        .update({
          retry_count: evt.retry_count + 1,
          last_error: msg,
          status: evt.retry_count + 1 >= 5 ? "failed" : "pending",
        })
        .eq("id", evt.id);
      failed++;
    }
  }

  return NextResponse.json({ reported, failed });
}
```

- [ ] **Step 2: Configure Vercel cron**

Create or modify `roi-plus/vercel.json`:
```json
{
  "crons": [
    {
      "path": "/api/cron/report-overages",
      "schedule": "*/5 * * * *"
    },
    {
      "path": "/api/cron/orphan-sweep",
      "schedule": "0 * * * *"
    }
  ]
}
```

- [ ] **Step 3: Add CRON_SECRET to env**

Append to `roi-plus/.env.local`:
```
CRON_SECRET=<generate via openssl rand -hex 32>
```

- [ ] **Step 4: Commit**

```bash
git add roi-plus/app/api/cron/report-overages/route.ts roi-plus/vercel.json
git commit -m "feat(cron): report pending voice overages to Stripe every 5 min"
```

---

## Task 10: Orphan Session Sweeper Cron

**Files:**
- Create: `roi-plus/app/api/cron/orphan-sweep/route.ts`

- [ ] **Step 1: Implement sweeper**

Create `roi-plus/app/api/cron/orphan-sweep/route.ts`:
```typescript
import { NextRequest, NextResponse } from "next/server";
import { serviceClient } from "@/lib/supabase/service";

export const runtime = "nodejs";

export async function GET(req: NextRequest) {
  if (req.headers.get("authorization") !== `Bearer ${process.env.CRON_SECRET}`) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const supabase = serviceClient();
  const sixHoursAgo = new Date(Date.now() - 6 * 60 * 60 * 1000).toISOString();

  const { data: orphans, error } = await supabase
    .from("voice_sessions")
    .update({ status: "orphaned" })
    .eq("status", "active")
    .lt("started_at", sixHoursAgo)
    .select("id");

  if (error) {
    return NextResponse.json({ error: error.message }, { status: 500 });
  }

  return NextResponse.json({ orphaned: orphans?.length ?? 0 });
}
```

- [ ] **Step 2: Commit**

```bash
git add roi-plus/app/api/cron/orphan-sweep/route.ts
git commit -m "feat(cron): mark stale active sessions as orphaned hourly"
```

---

## Task 11: Integrate Session Start into Jarvis Voice

**Files:**
- Modify: `roi-plus/components/modules/jarvis/jarvis-voice.tsx`

- [ ] **Step 1: Read current implementation**

Run: `Read roi-plus/components/modules/jarvis/jarvis-voice.tsx` to locate the `startSession` call site (around line 120 per summary). Note: this file uses `@elevenlabs/react` ConversationProvider pattern.

- [ ] **Step 2: Add session-start fetch before ElevenLabs connect**

In `jarvis-voice.tsx`, locate the function containing `await startSession({ agentId: AGENT_ID, connectionType: "websocket" })`. Replace with:
```typescript
// Call our gate first
const gateRes = await fetch("/api/voice/session/start", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ agent_type: "jarvis" }),
});

if (!gateRes.ok) {
  const body = await gateRes.json().catch(() => ({}));
  setError(
    body.reason === "past_due"
      ? "Your payment failed. Please update billing to continue using voice."
      : body.reason === "hard_limit"
      ? "Voice usage has been paused for this account. Contact support."
      : body.reason === "canceled"
      ? "Your subscription is canceled. Reactivate to use voice."
      : "Voice is unavailable. Try again in a moment.",
  );
  return;
}

const gate = (await gateRes.json()) as {
  warning?: "approaching_limit" | "in_overage";
  remainingMinutes: number;
  overageRateCents: number;
};
setWarning(gate.warning ?? null);
setRemainingMinutes(gate.remainingMinutes);

await startSession({ agentId: AGENT_ID, connectionType: "websocket" });
```

Add these useState hooks near the top of the component:
```typescript
const [warning, setWarning] = useState<"approaching_limit" | "in_overage" | null>(null);
const [remainingMinutes, setRemainingMinutes] = useState<number | null>(null);
```

- [ ] **Step 3: Add banner render near the top of the rendered UI**

Inside the connected-session UI block, before the mic controls, render:
```tsx
{warning === "approaching_limit" && remainingMinutes !== null && (
  <div className="rounded-md bg-yellow-500/10 border border-yellow-500/30 px-3 py-2 text-xs text-yellow-700 dark:text-yellow-400">
    {remainingMinutes} min left this billing period
  </div>
)}
{warning === "in_overage" && (
  <div className="rounded-md bg-orange-500/10 border border-orange-500/30 px-3 py-2 text-xs text-orange-700 dark:text-orange-400">
    You're in overage — $0.20/min after included minutes.
  </div>
)}
```

- [ ] **Step 4: Commit**

```bash
git add roi-plus/components/modules/jarvis/jarvis-voice.tsx
git commit -m "feat(jarvis): gate voice starts through billing guard + show banners"
```

---

## Task 12: Integrate Session Start into Role-Play

**Files:**
- Modify: `roi-plus/components/modules/training/roleplay-session.tsx`

- [ ] **Step 1: Add gate fetch before `startSession` call**

In `roleplay-session.tsx`, inside `handleStart`, before `await startSession({ agentId: ROLEPLAY_AGENT_ID, ... })`, add:
```typescript
const gateRes = await fetch("/api/voice/session/start", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ agent_type: "roleplay", metadata: { scenario_id: scenario.id } }),
});

if (!gateRes.ok) {
  const body = await gateRes.json().catch(() => ({}));
  setError(
    body.reason === "past_due"
      ? "Your payment failed. Update billing to continue."
      : body.reason === "hard_limit"
      ? "Voice usage paused for this account. Contact support."
      : "Voice is unavailable right now.",
  );
  return;
}

const gate = (await gateRes.json()) as {
  warning?: "approaching_limit" | "in_overage";
  remainingMinutes: number;
};
setVoiceWarning(gate.warning ?? null);
setVoiceRemaining(gate.remainingMinutes);
```

Add state hooks at the top of `VoiceSession`:
```typescript
const [voiceWarning, setVoiceWarning] = useState<"approaching_limit" | "in_overage" | null>(null);
const [voiceRemaining, setVoiceRemaining] = useState<number | null>(null);
```

- [ ] **Step 2: Render banner in pre-session brief screen**

Inside the `if (!started)` block, above the scenario brief card, add:
```tsx
{voiceWarning === "approaching_limit" && voiceRemaining !== null && (
  <div className="rounded-md bg-yellow-500/10 border border-yellow-500/30 px-3 py-2 text-xs text-yellow-700 dark:text-yellow-400">
    {voiceRemaining} min left this period
  </div>
)}
{voiceWarning === "in_overage" && (
  <div className="rounded-md bg-orange-500/10 border border-orange-500/30 px-3 py-2 text-xs text-orange-700 dark:text-orange-400">
    In overage — $0.20/min after included minutes.
  </div>
)}
```

- [ ] **Step 3: Commit**

```bash
git add roi-plus/components/modules/training/roleplay-session.tsx
git commit -m "feat(roleplay): gate voice starts through billing guard + show banners"
```

---

## Task 13: Settings Billing Tab

**Files:**
- Create: `roi-plus/app/(app)/settings/billing/page.tsx`
- Create: `roi-plus/app/api/billing/portal/route.ts`

- [ ] **Step 1: Implement server-rendered billing page**

Create `roi-plus/app/(app)/settings/billing/page.tsx`:
```typescript
import { createClient } from "@/lib/supabase/server";
import { PLANS } from "@/lib/billing/plans";
import { redirect } from "next/navigation";

export default async function BillingPage() {
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (!user) redirect("/login");

  const { data: billing } = await supabase
    .from("billing_accounts")
    .select("*")
    .eq("user_id", user.id)
    .maybeSingle();

  const { data: period } = await supabase
    .from("voice_usage_periods")
    .select("*")
    .eq("user_id", user.id)
    .order("period_end", { ascending: false })
    .limit(1)
    .maybeSingle();

  const plan = billing ? PLANS[billing.plan_tier as keyof typeof PLANS] : null;
  const usedPct = period
    ? Math.min(100, (Number(period.used_minutes) / period.included_minutes) * 100)
    : 0;
  const pendingOverageDollars = period
    ? ((Number(period.overage_minutes) * Number(period.overage_rate_snapshot))).toFixed(2)
    : "0.00";

  return (
    <div className="max-w-2xl space-y-6 p-6">
      <h1 className="text-2xl font-semibold">Billing</h1>

      {!billing && (
        <div className="rounded-lg border p-4 text-sm text-muted-foreground">
          No subscription on file. <a href="/pricing" className="underline">Choose a plan</a> to get started.
        </div>
      )}

      {billing && plan && (
        <>
          <div className="rounded-lg border p-5 space-y-2">
            <div className="flex justify-between">
              <div>
                <p className="text-xs text-muted-foreground">Current plan</p>
                <p className="text-lg font-medium">{plan.displayName}</p>
              </div>
              <p className="text-lg">${(plan.basePriceCents / 100).toFixed(0)}/mo</p>
            </div>
            <p className="text-xs text-muted-foreground">
              Renews {billing.current_period_end
                ? new Date(billing.current_period_end).toLocaleDateString()
                : "—"}
            </p>
          </div>

          <div className="rounded-lg border p-5 space-y-3">
            <p className="text-sm font-medium">Voice usage this period</p>
            <div className="h-2 w-full overflow-hidden rounded-full bg-muted">
              <div className="h-full bg-primary" style={{ width: `${usedPct}%` }} />
            </div>
            <div className="flex justify-between text-xs text-muted-foreground">
              <span>
                {Number(period?.used_minutes ?? 0).toFixed(0)} / {plan.includedMinutes} min
              </span>
              <span>
                {Number(period?.overage_minutes ?? 0) > 0
                  ? `+${Number(period?.overage_minutes).toFixed(0)} min overage`
                  : ""}
              </span>
            </div>
            {Number(period?.overage_minutes ?? 0) > 0 && (
              <p className="text-xs">
                Pending overage charge: <strong>${pendingOverageDollars}</strong>
              </p>
            )}
          </div>

          <form action="/api/billing/portal" method="post">
            <button
              type="submit"
              className="rounded-md border px-4 py-2 text-sm hover:bg-muted"
            >
              Manage subscription
            </button>
          </form>
        </>
      )}
    </div>
  );
}
```

- [ ] **Step 2: Implement Stripe Customer Portal endpoint**

Create `roi-plus/app/api/billing/portal/route.ts`:
```typescript
import { NextRequest, NextResponse } from "next/server";
import { createClient } from "@/lib/supabase/server";
import { stripeClient } from "@/lib/billing/stripe-webhook";
import { serviceClient } from "@/lib/supabase/service";

export async function POST(req: NextRequest) {
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (!user) return NextResponse.redirect(new URL("/login", req.url));

  const svc = serviceClient();
  const { data: billing } = await svc
    .from("billing_accounts")
    .select("stripe_customer_id")
    .eq("user_id", user.id)
    .maybeSingle();

  if (!billing?.stripe_customer_id) {
    return NextResponse.redirect(new URL("/settings/billing", req.url));
  }

  const stripe = stripeClient();
  const portal = await stripe.billingPortal.sessions.create({
    customer: billing.stripe_customer_id,
    return_url: new URL("/settings/billing", req.url).toString(),
  });

  return NextResponse.redirect(portal.url, 303);
}
```

- [ ] **Step 3: Commit**

```bash
git add roi-plus/app/\(app\)/settings/billing/page.tsx roi-plus/app/api/billing/portal/route.ts
git commit -m "feat(settings): add billing page with usage meter and portal link"
```

---

## Task 14: End-to-End Validation

**Files:** none (verification only)

- [ ] **Step 1: Run full test suite**

Run from `roi-plus/`:
```bash
npx vitest run
```
Expected: all tests PASS (voice-guard: 7, usage-recorder: 4, elevenlabs-webhook: 3).

- [ ] **Step 2: Run build to catch type errors**

```bash
npm run build
```
Expected: successful build, no type errors.

- [ ] **Step 3: Manual flow test in local dev**

1. Start dev: `npm run dev`
2. Create test user, manually insert a `billing_accounts` row:
   ```sql
   insert into billing_accounts (user_id, stripe_customer_id, plan_tier, status, current_period_start, current_period_end)
   values ('<your-user-id>', 'cus_test', 'pro', 'active', now(), now() + interval '30 days');
   ```
3. Open Jarvis voice module → verify session starts, banner absent
4. Simulate ElevenLabs webhook via curl:
   ```bash
   BODY='{"conversation_id":"test_123","duration_seconds":120,"user_id":"<your-user-id>"}'
   SIG=$(echo -n "$BODY" | openssl dgst -sha256 -hmac "$ELEVENLABS_WEBHOOK_SECRET" | cut -d' ' -f2)
   curl -X POST http://localhost:3000/api/webhooks/elevenlabs/conversation-ended \
     -H "Content-Type: application/json" \
     -H "x-elevenlabs-signature: $SIG" \
     -d "$BODY"
   ```
5. Query DB:
   ```sql
   select used_minutes, overage_minutes from voice_usage_periods where user_id = '<your-user-id>';
   ```
   Expected: `used_minutes = 2.00`, `overage_minutes = 0`.
6. Bump used_minutes to 355 manually, trigger another webhook with `duration_seconds: 600` (10 min), re-query:
   Expected: `used_minutes = 365`, `overage_minutes = 5`.
7. Check `voice_overage_events`:
   ```sql
   select minutes, unit_amount_cents, status from voice_overage_events order by created_at desc limit 1;
   ```
   Expected: `minutes = 5.00`, `unit_amount_cents = 100`, `status = 'pending'`.
8. Trigger cron manually:
   ```bash
   curl http://localhost:3000/api/cron/report-overages -H "Authorization: Bearer $CRON_SECRET"
   ```
   Expected: `{"reported": 1, "failed": 0}` (if Stripe test customer correctly configured).

- [ ] **Step 4: Visit /settings/billing — verify usage meter renders with correct values.**

- [ ] **Step 5: If all pass, commit any final fixes.**

---

## Out of scope (deferred to separate plans)

Per the spec §10, these are NOT in this plan:
- Checkout/signup flow (`billing-onboarding` plan)
- Team/brokerage billing
- Annual plans
- Mid-period proration
- Claude/Supabase/SMS caps
- Admin minute-grant UI
- Finance reporting dashboard
