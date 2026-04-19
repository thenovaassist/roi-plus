# Voice Usage Tracking & Overage Billing — Design Spec

**Date:** 2026-04-18
**Status:** Approved, pending implementation plan
**Owner:** Chato
**Depends on:** none (net-new system)
**Blocks:** public beta launch (cost control required before opening waitlist)

---

## 1. Purpose

ROI+ sells Jarvis (voice assistant) and Role-Play Lab (voice training) as core features. ElevenLabs Conversational AI voice costs us roughly $0.10/min at standard tier. At scale, unlimited voice usage would consume 27–54% of revenue and a small cohort of heavy users (1–2%) can alone erase monthly profit.

This spec defines a metered-billing system that:

- Caps each plan at a fixed number of included voice minutes per month
- Continues service past the cap with transparent per-minute overage pricing
- Reports overages to Stripe for billing on the user's next invoice
- Surfaces usage status to the user in real time so there are no surprises
- Prevents runaway overage (bug / abuse) via a hard ceiling

## 2. Business rationale

| Lever | Without this system | With this system |
|---|---|---|
| Voice % of revenue at 10k users (Scenario 2) | 27–54% | 15–25% |
| Gross margin at 10k users | ~27% | 60–70% |
| Runaway-user blast radius | Unbounded ($500+/mo per user) | Capped at 10× included, flagged for review |
| Heavy-user unit economics | Margin-negative | Margin-positive (overage at 2–4× cost) |

## 3. Plan structure

All plans are monthly recurring with a bundled metered overage price.

| Tier | Base (monthly) | Included voice | Overage rate | Stripe base price ID | Stripe meter ID |
|---|---|---|---|---|---|
| Starter | $99.00 | 180 min | $0.20/min | `plan_starter_v1` | `meter_voice_starter` |
| Pro (default) | $149.00 | 360 min | $0.20/min | `plan_pro_v1` | `meter_voice_pro` |
| Power | $299.00 | 1,200 min | $0.15/min | `plan_power_v1` | `meter_voice_power` |

The `users.subscription_tier` enum is expanded from `('pro', 'team', 'elite')` to `('starter', 'pro', 'power')`. A migration maps existing `pro` rows → `pro`, `team` → `power`, `elite` → `power`.

## 4. Database schema

Four new tables in `public` schema. All tables use the existing `organizations` / `users` FK pattern and enable RLS matching the conventions in migration `00001_foundation.sql`.

### 4.1 `voice_sessions`
One row per ElevenLabs conversation (Jarvis or Role-Play).

```sql
create table public.voice_sessions (
  id                           uuid primary key default uuid_generate_v4(),
  user_id                      uuid not null references public.users(id) on delete cascade,
  organization_id              uuid not null references public.organizations(id) on delete cascade,
  agent_type                   text not null check (agent_type in ('jarvis', 'roleplay')),
  elevenlabs_conversation_id   text unique,
  started_at                   timestamptz not null default now(),
  ended_at                     timestamptz,
  duration_seconds             int,
  billed_minutes               numeric(8,2),
  status                       text not null default 'active' check (status in ('active', 'completed', 'failed', 'orphaned')),
  metadata                     jsonb default '{}',
  created_at                   timestamptz not null default now()
);

create index idx_voice_sessions_user_period on public.voice_sessions(user_id, started_at desc);
create index idx_voice_sessions_elevenlabs_id on public.voice_sessions(elevenlabs_conversation_id);
create index idx_voice_sessions_status on public.voice_sessions(status) where status = 'active';
```

- `billed_minutes = ceil(duration_seconds / 60)` — rounded UP to the minute per ElevenLabs billing behavior
- `status = 'orphaned'` set by a cron sweep: sessions `active` > 6 hours with no end event (browser closed without webhook fire)
- `metadata` stores `{scenario_id}` for role-play, `{action_count, user_interrupted}` for Jarvis

### 4.2 `voice_usage_periods`
Rolling per-user monthly bucket keyed to the user's Stripe billing period.

```sql
create table public.voice_usage_periods (
  id                      uuid primary key default uuid_generate_v4(),
  user_id                 uuid not null references public.users(id) on delete cascade,
  period_start            date not null,
  period_end              date not null,
  included_minutes        int not null,
  used_minutes            numeric(10,2) not null default 0,
  overage_minutes         numeric(10,2) not null default 0,
  plan_tier_snapshot      text not null check (plan_tier_snapshot in ('starter', 'pro', 'power')),
  overage_rate_snapshot   numeric(6,4) not null,
  created_at              timestamptz not null default now(),
  updated_at              timestamptz not null default now(),
  unique(user_id, period_start)
);

create index idx_voice_usage_user_current on public.voice_usage_periods(user_id, period_end desc);
```

- Snapshot fields (`plan_tier_snapshot`, `overage_rate_snapshot`, `included_minutes`) are locked at period start. Plan changes mid-period do NOT retroactively alter an open period's rates.
- Period boundaries align with the user's Stripe subscription `current_period_start` / `current_period_end`.
- `overage_minutes = max(0, used_minutes - included_minutes)` — denormalized for speed but recomputed on each update.

### 4.3 `voice_overage_events`
Immutable audit trail of every overage increment reported to Stripe.

```sql
create table public.voice_overage_events (
  id                       uuid primary key default uuid_generate_v4(),
  user_id                  uuid not null references public.users(id) on delete cascade,
  voice_session_id         uuid not null references public.voice_sessions(id) on delete cascade,
  usage_period_id          uuid not null references public.voice_usage_periods(id) on delete cascade,
  minutes                  numeric(8,2) not null,
  unit_amount_cents        int not null,
  stripe_usage_record_id   text,
  status                   text not null default 'pending' check (status in ('pending', 'reported', 'failed', 'skipped')),
  retry_count              int not null default 0,
  last_error               text,
  reported_at              timestamptz,
  created_at               timestamptz not null default now()
);

create index idx_voice_overage_pending on public.voice_overage_events(status, created_at) where status = 'pending';
create index idx_voice_overage_user on public.voice_overage_events(user_id, created_at desc);
```

- `status = 'skipped'` used when a voice session is fully inside included minutes (no Stripe report needed but we keep the row for consistency).
- Events are append-only. Amendments (rare, e.g., duration corrections) create new rows with negative `minutes`.

### 4.4 `billing_accounts`
Stripe customer/subscription link. One-to-one with user.

```sql
create table public.billing_accounts (
  user_id                      uuid primary key references public.users(id) on delete cascade,
  stripe_customer_id           text unique,
  stripe_subscription_id       text unique,
  stripe_base_price_id         text,
  stripe_meter_subscription_item_id  text,
  plan_tier                    text not null check (plan_tier in ('starter', 'pro', 'power')),
  status                       text not null default 'trialing' check (status in ('active', 'past_due', 'canceled', 'trialing', 'incomplete')),
  current_period_start         timestamptz,
  current_period_end           timestamptz,
  cancel_at_period_end         boolean not null default false,
  trial_ends_at                timestamptz,
  created_at                   timestamptz not null default now(),
  updated_at                   timestamptz not null default now()
);

create index idx_billing_stripe_customer on public.billing_accounts(stripe_customer_id);
create index idx_billing_period_end on public.billing_accounts(current_period_end);
```

- `stripe_meter_subscription_item_id` is the subscription item tied to the metered price. Kept optional — only populated if we fall back to the legacy usage records API. Default path uses Stripe's new Meter Events API keyed on `stripe_customer_id` (see §5.6).
- Row created when user completes checkout. Sync is event-driven via Stripe webhooks (`customer.subscription.created/updated/deleted`, `invoice.payment_failed`, etc.).

### 4.5 Row-level security

```sql
alter table public.voice_sessions enable row level security;
alter table public.voice_usage_periods enable row level security;
alter table public.voice_overage_events enable row level security;
alter table public.billing_accounts enable row level security;

create policy "voice_sessions_self" on public.voice_sessions
  for all using (user_id = auth.uid());

create policy "voice_usage_self" on public.voice_usage_periods
  for select using (user_id = auth.uid());

create policy "voice_overage_self_read" on public.voice_overage_events
  for select using (user_id = auth.uid());

create policy "billing_self" on public.billing_accounts
  for select using (user_id = auth.uid());
```

All writes go through `service_role` (API routes / webhooks). Users can read their own rows but never write directly.

## 5. System components

### 5.1 `/api/voice/session/start` — gate before ElevenLabs connection

**Purpose:** Called by the client *before* calling `useConversationControls().startSession()`. Returns permission to proceed and current overage status.

**Request:** `POST { agent_type: 'jarvis' | 'roleplay', metadata?: object }`

**Response:**
```ts
{
  allowed: boolean
  reason?: 'past_due' | 'canceled' | 'hard_limit' | 'no_subscription'
  warning?: 'approaching_limit' | 'in_overage'
  remaining_minutes: number       // within included; negative if over
  overage_rate_cents: number
  session_id: string              // our voice_sessions row id
  included_minutes: number
  used_minutes: number
}
```

**Logic:**
1. Call `guardVoiceSessionStart(userId)` — see §5.4.
2. If `allowed === false`: return 402 (Payment Required) or 403 depending on reason. No row inserted.
3. If `allowed === true`: insert `voice_sessions` row with `status='active'`, `started_at=now()`. Return session_id + usage data.

### 5.2 `/api/webhooks/elevenlabs/conversation-ended` — usage recorder

**Purpose:** ElevenLabs calls this when a conversation completes (normally or abnormally).

**Request:** webhook payload (signed via HMAC). Expected fields: `conversation_id`, `duration_seconds`, `ended_at`, `user_id` (set via client tools during connection start).

**Response:** 200 OK within 10 seconds. All heavy work is async.

**Logic:**
1. Validate HMAC signature with `ELEVENLABS_WEBHOOK_SECRET`. Reject on mismatch.
2. Look up `voice_sessions` by `elevenlabs_conversation_id`. If not found, insert a new row (handles race condition where webhook arrives before session-start response persisted).
3. Update: `ended_at`, `duration_seconds`, `billed_minutes = ceil(duration_seconds / 60)`, `status='completed'`.
4. Call `recordUsage(sessionId)` — §5.5.
5. Return 200.

If step 4 throws, log and still return 200 (webhook retries create duplicates; better to let cron reconcile).

### 5.3 `/api/webhooks/stripe` — billing state sync

Handles the standard Stripe events that drive `billing_accounts.status` and `current_period_*` fields:
- `customer.subscription.created` — insert/upsert billing_accounts row
- `customer.subscription.updated` — update plan_tier, period boundaries, status
- `customer.subscription.deleted` — status='canceled'
- `invoice.payment_failed` — status='past_due'
- `invoice.payment_succeeded` — status='active' (clears past_due)
- `customer.subscription.trial_will_end` — notification hook (email 3 days before)

Each handler wraps in idempotency check (Stripe event_id stored in a dedicated `stripe_events` dedupe table).

### 5.4 `lib/billing/voice-guard.ts` — the middleware

**Signature:**
```ts
export async function guardVoiceSessionStart(userId: string): Promise<GuardResult>
```

**Logic:**
1. Fetch `billing_accounts` for user.
   - No row: return `{ allowed: false, reason: 'no_subscription' }`.
   - `status === 'canceled'`: `{ allowed: false, reason: 'canceled' }`.
   - `status === 'past_due'`: `{ allowed: false, reason: 'past_due' }`.
2. Fetch or create current `voice_usage_periods` row:
   - If current period row missing, create one using `billing_accounts.current_period_start/end`, `plan_tier`, and the plan's included minutes + overage rate from a constant map.
3. Compute `used_minutes + sum(billed_minutes of active sessions)` → effective usage.
4. Thresholds:
   - `effective < 0.8 × included` → `{ allowed: true }`
   - `0.8 ≤ effective < 1.0 × included` → `{ allowed: true, warning: 'approaching_limit' }`
   - `1.0 × included ≤ effective < 10 × included` → `{ allowed: true, warning: 'in_overage' }`
   - `effective ≥ 10 × included` → `{ allowed: false, reason: 'hard_limit' }`
5. Return `remaining_minutes = included - used_minutes`, `overage_rate_cents` from the period snapshot.

### 5.5 `lib/billing/voice-usage-recorder.ts`

**Purpose:** Updates usage period and queues overage event in one transaction.

**Logic:**
```
recordUsage(sessionId):
  Begin transaction
    SELECT voice_sessions FOR UPDATE
    SELECT voice_usage_periods for user FOR UPDATE
    prior_overage = period.overage_minutes
    period.used_minutes += session.billed_minutes
    period.overage_minutes = max(0, period.used_minutes - period.included_minutes)
    new_overage_delta = period.overage_minutes - prior_overage
    UPDATE voice_usage_periods
    IF new_overage_delta > 0:
      INSERT voice_overage_events (status='pending', minutes=delta, unit_amount_cents=...)
    ELSE:
      INSERT voice_overage_events (status='skipped', minutes=0)
  Commit
```

The `FOR UPDATE` locks prevent two concurrent webhooks from double-counting (a user can't have two voice sessions simultaneously, but retries and cron sweeps create the risk).

### 5.6 Overage reporter cron (Vercel scheduled function)

**Schedule:** every 5 minutes.

**Logic:**
1. Select `voice_overage_events WHERE status = 'pending' AND retry_count < 5` (limit 100).
2. For each: POST to Stripe `/v1/billing/meter_events` with `event_name='voice_overage_minutes'`, `payload={ stripe_customer_id, value: minutes }`. Stripe's new Meter Events API is customer-scoped (not subscription-item-scoped like the legacy `usage_records` endpoint). This is the path for all new metered billing in Stripe as of 2024.
3. On success: `status='reported'`, `stripe_usage_record_id=<id>`, `reported_at=now()`.
4. On failure: `retry_count++`, `last_error=<msg>`. Exponential backoff handled by the 5-min schedule + retry_count filter.
5. After retry_count = 5: Sentry alert, manual intervention.

### 5.7 Orphan sweeper cron

**Schedule:** hourly.

**Logic:**
1. Find `voice_sessions WHERE status = 'active' AND started_at < now() - interval '6 hours'`.
2. Mark `status='orphaned'`. Do NOT bill these (we can't prove they ran). Log for investigation.

## 6. End-to-end data flow (happy path)

```
┌──────────────┐                                               ┌─────────────┐
│  User clicks │                                               │  ElevenLabs │
│   "Talk to   │                                               │  Conv AI    │
│   Jarvis"    │                                               └──────┬──────┘
└──────┬───────┘                                                      │
       │                                                              │
       ▼                                                              │
┌──────────────────────────┐                                          │
│ POST /api/voice/session/ │                                          │
│         start            │                                          │
│                          │                                          │
│  guardVoiceSessionStart()│                                          │
│  + INSERT voice_sessions │                                          │
│   (status='active')      │                                          │
└──────┬───────────────────┘                                          │
       │ { session_id, allowed, warning, remaining }                  │
       ▼                                                              │
┌──────────────────────────┐                                          │
│ Client shows banner if   │                                          │
│ warning set, then calls  │─────────startSession(agentId)───────────▶│
│ ElevenLabs SDK           │                                          │
└──────────────────────────┘                                          │
                                                                      │
       [ User converses with Jarvis for N seconds ]                   │
                                                                      │
                           ─ endSession() or browser close ──────────◀│
                                                                      │
                           ────── conversation.ended webhook ────────▶│
┌──────────────────────────┐                                          │
│ POST /api/webhooks/      │◀─────────────────────────────────────────┘
│ elevenlabs/conversation- │
│ ended                    │
│                          │
│ Validate HMAC            │
│ UPDATE voice_sessions    │
│ recordUsage(session_id)  │
│  └─ UPDATE usage_periods │
│  └─ INSERT overage_event │
│     (status='pending')   │
└──────┬───────────────────┘
       │ 200 OK (fast)
       ▼
                                       ┌──────────────────────────┐
   [ every 5 min ]                     │ Cron: overage reporter   │
                                       │                          │
                                       │ SELECT events WHERE      │
                                       │   status='pending'       │
                                       │                          │
                                       │ POST Stripe meter_events │
                                       │ UPDATE status='reported' │
                                       └──────────────────────────┘
                                                    │
                                                    ▼
                                       [ Month-end: Stripe bills  ]
                                       [ base + metered overages ]
```

## 7. UI surfaces

### 7.1 Voice-start banner (in Jarvis + Role-Play modals)

Rendered from the `/api/voice/session/start` response:

| Condition | Banner |
|---|---|
| No warning | (none) |
| `warning = 'approaching_limit'` | Yellow: `"N min left this month"` |
| `warning = 'in_overage'` | Orange: `"You're in overage. $0.XX/min after your included minutes."` |
| `allowed = false, reason = 'past_due'` | Red blocker: `"Payment failed. Update billing to continue."` + link to settings |
| `allowed = false, reason = 'hard_limit'` | Red blocker: `"Voice usage paused for review. Contact support."` |

### 7.2 Settings → Billing tab (new)

- Current plan card (tier, base price, renewal date)
- Usage ring: `used / included` minutes this period, with overage tally below
- Pending overage charges: `$XX.XX based on Y min of overage so far`
- Invoice history (list, fetched from Stripe `invoices.list` via server action)
- "Manage plan" button → Stripe Customer Portal session
- "Cancel subscription" button → Stripe Customer Portal

### 7.3 Post-session toast

After `/api/training/score` or equivalent returns:
> `"Session saved. 12 min used. Total: 340 / 360 min this month."`

### 7.4 Monthly summary email

Sent 1 day after period close by a cron + email service:
> `"Your ROI+ usage last month: 360 min included + 47 min overage = $158.40. Next invoice: [date]."`

## 8. Error handling

| Failure mode | Response |
|---|---|
| `/api/voice/session/start` throws | Client shows `"Could not start voice session. Try again."` — no ElevenLabs call |
| ElevenLabs webhook never fires (user closes browser) | Orphan sweeper marks session `orphaned` at 6hr; no billing impact |
| ElevenLabs webhook signature invalid | Return 401, do not process |
| Stripe API 500 on usage record | Cron retries up to 5x with backoff; Sentry alert on 5th |
| Race: two webhooks for same conversation_id | Idempotency: `voice_sessions.elevenlabs_conversation_id` is UNIQUE; second insert fails, we look up existing and update only |
| User cancels subscription mid-session | Active session completes; no new sessions allowed after `status='canceled'` |
| Plan change mid-period | New plan's `plan_tier` stored in billing_accounts; next period row created with new included/rate; current period continues at old rates |

## 9. Security considerations

- Stripe webhook signature verification required (`STRIPE_WEBHOOK_SECRET`)
- ElevenLabs webhook HMAC verification required (`ELEVENLABS_WEBHOOK_SECRET`)
- `stripe_customer_id` is PII-adjacent — not exposed to client, not logged
- Service role writes only for usage tables; users can read but not write their own usage
- Rate limiting on `/api/voice/session/start`: 60 req/min per user (prevents DoS-driven inflation of active sessions)

## 10. Scope boundaries (out-of-scope for this spec)

Deferred to separate specs:
- **Checkout / signup flow** — new spec `billing-onboarding`. Assumes users have a `billing_accounts` row when they hit voice features.
- **Team/brokerage billing** — multi-seat subscriptions, pooled minutes. New spec `team-billing`.
- **Annual plans** — monthly only in v1. New spec `annual-plans`.
- **Proration of plan changes mid-period** — Stripe handles base, but custom carryover logic for unused minutes is deferred.
- **Caps on Claude API / Supabase / SMS** — voice is the 50-65% cost driver; other caps deferred.
- **Admin UI for per-customer minute grants** — manual DB edits for v1 enterprise deals.
- **Revenue dashboard / finance reporting** — separate analytics spec.
- **Jarvis text-only mode fallback when over hard limit** — in v1, hard limit blocks voice entirely. Text-only degradation comes later.

## 11. Success criteria

- Zero unbilled voice minutes after 1,000 test sessions across all plans
- `voice_usage_periods.used_minutes` matches sum of `voice_sessions.billed_minutes` within ±0.5% (accounting for rounding)
- Stripe reported minutes match `voice_overage_events.minutes WHERE status='reported'` exactly
- Cron reporter keeps pending queue at < 100 events at steady state
- 80% warning fires before any user enters overage in their first period
- Hard limit blocks never fire for a legitimate user in beta (tune if they do)

## 12. Metrics to instrument (day 1)

- `voice.session.started` (with agent_type, plan_tier, in_overage flag)
- `voice.session.completed` (with billed_minutes)
- `voice.overage.reported_to_stripe` (with amount, user)
- `voice.guard.blocked` (with reason)
- `voice.webhook.failed` (with error class)

These go to whatever telemetry stack is current (Vercel Analytics + Sentry at minimum).

---

## Appendix A — Implementation order (for writing-plans)

1. Schema migration `00008_billing_voice.sql` — creates all 4 tables + RLS + enum expansion + data migration
2. Stripe products/prices/meters — one-time setup via Stripe Dashboard or `stripe fixtures` CLI
3. `lib/billing/voice-guard.ts` + unit tests
4. `lib/billing/voice-usage-recorder.ts` + unit tests
5. `/api/voice/session/start` route + integration tests
6. `/api/webhooks/elevenlabs/conversation-ended` route + webhook signature test
7. Instrument existing `components/modules/jarvis/jarvis-voice.tsx` to call session-start before `startSession()`
8. Instrument existing `components/modules/training/roleplay-session.tsx` (same)
9. `/api/webhooks/stripe` route + event handlers
10. Overage reporter cron (Vercel cron config)
11. Orphan sweeper cron
12. Settings → Billing tab UI
13. Voice banners in Jarvis + Role-Play modals
14. End-to-end test: mock ElevenLabs webhook, verify Stripe usage record created
