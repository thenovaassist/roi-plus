# Prospecting Engine — Design Spec

**Date:** 2026-04-15
**Status:** Approved
**Author:** Brainstorming session — Claude + Chato

---

## 1. Overview

The Prospecting Engine is a lead generation module that actively FINDS potential sellers. It combines property data APIs, expired listing imports, FSBO detection, and distressed property signals to identify homeowners likely to sell. Prospects are scored by AI, managed through a pipeline, and contacted via autonomous outreach (manual review or full autopilot).

Two subsystems:
- **Prospect Finder** — discovers new prospects from multiple data sources
- **Prospect Pipeline** — manages prospects through stages with AI scoring and outreach

---

## 2. Prospect Finder — Data Engine

### Input Channels

| Channel | How it works | Data source |
|---|---|---|
| Property Data Search | Agent defines criteria (zip, equity %, ownership length, property type). System queries API. | ATTOM / BatchData / PropStream adapter |
| Expired Listings Import | Upload expired listing CSV from MLS or pull from API. | CSV upload or MLS data API |
| FSBO Detection | Scheduled scrape of public FSBO listings (Zillow FSBO, Craigslist, Facebook Marketplace). | Web scraping via Supabase Edge Function cron |
| Pre-foreclosure / Distressed | Query property data API for pre-foreclosure, tax liens, probate. | ATTOM / BatchData adapter |
| Manual Add | Agent manually enters a prospect. | Direct input form |
| CSV Bulk Import | Upload any prospect list. Column mapping (reuse existing CSV import pattern). | CSV file |

### Property Data Adapter Interface

```typescript
interface PropertyDataAdapter {
  name: string;
  searchProperties(criteria: PropertySearchCriteria): Promise<PropertyResult[]>;
  enrichProperty(address: string): Promise<PropertyDetails>;
  skipTrace(name: string, address: string): Promise<ContactInfo>;
}

interface PropertySearchCriteria {
  zip_codes: string[];
  min_equity_percent?: number;
  max_equity_percent?: number;
  min_ownership_years?: number;
  property_types?: ("sfr" | "condo" | "multi" | "townhouse")[];
  motivation_signals?: ("expired" | "fsbo" | "pre_foreclosure" | "absentee" | "high_equity" | "vacant")[];
  limit?: number;
}

interface PropertyResult {
  external_id: string;
  owner_first_name: string;
  owner_last_name: string | null;
  property_address: string;
  city: string;
  state: string;
  zip: string;
  estimated_value: number | null;
  estimated_equity: number | null;
  equity_percent: number | null;
  ownership_years: number | null;
  property_type: string | null;
  motivation_signals: string[];
}

interface PropertyDetails extends PropertyResult {
  owner_phone: string | null;
  owner_email: string | null;
  bedrooms: number | null;
  bathrooms: number | null;
  sqft: number | null;
  year_built: number | null;
  last_sale_date: string | null;
  last_sale_price: number | null;
  tax_amount: number | null;
  mortgage_balance: number | null;
}

interface ContactInfo {
  phones: string[];
  emails: string[];
}
```

Pluggable adapter pattern — same as CRM adapters. ATTOM or BatchData first (whichever the user has API access to), add more later. CSV import as universal fallback.

---

## 3. Prospect Pipeline — Stages + AI Scoring

### Pipeline Stages

```
New → Researching → Outreach → Responded → Appointment → Converting → Archived
```

| Stage | What it means | Auto-actions |
|---|---|---|
| New | Discovered by Finder. Raw, not yet qualified. | AI scores on arrival. Score < 20 auto-archives. |
| Researching | AI enriching — pulling property data, skip tracing. | Background enrichment runs. |
| Outreach | Has contact info, scored 50+. Ready for contact. | Manual: appears in review queue. Autopilot: bot sends. |
| Responded | Replied to outreach. | AI classifies intent. Routes accordingly. |
| Appointment | Agreed to meet or wants CMA/valuation. | Creates task. Optionally creates a deal. |
| Converting | Signing listing agreement or submitting offer. | Converts to Deal in Deal Management. |
| Archived | Not interested, bad data, already sold, DNC. | Removed from active pipeline. |

### AI Prospect Scoring (0-100)

Claude analyzes each prospect's signals:

| Signal | Weight | Why |
|---|---|---|
| High equity (70%+) | +25 | Equity = motivation to sell |
| Long ownership (10+ years) | +15 | Sitting on appreciation |
| Expired listing (last 90 days) | +30 | Already tried to sell |
| FSBO | +20 | Wants to sell, needs help |
| Pre-foreclosure | +25 | Distressed = urgent |
| Absentee owner | +15 | Burden property |
| Recent divorce filing | +20 | Life event = forced sale |
| Vacant property | +10 | Carrying costs |
| Property value in agent's range | +10 | Business alignment |

Score determines routing:
- **80-100:** Hot → auto-move to Outreach (auto-send in autopilot)
- **50-79:** Warm → Outreach queue, agent reviews
- **20-49:** Nurture → sits in pipeline, re-scored monthly
- **0-19:** Auto-archive

---

## 4. Autonomous Outreach Engine

### Manual Review Mode (default)

1. Prospect enters Outreach stage
2. Claude drafts personalized message using prospect data (source-aware, NEPQ-style)
3. Draft appears in review queue — agent sees card + message + approve/edit/skip
4. Agent approves → sends via Twilio (text) or email
5. Responses classified by AI → routes to next stage

### Autopilot Mode (Elite tier)

Same flow but automated with guardrails:
- Daily outreach cap (configurable, default 100/day)
- Operating hours (8 AM - 8 PM agent timezone)
- Human-like pacing (30-90 second random delays)
- Compliance: opt-out handling, DNC check, TCPA footer
- Escalation: urgent/distressed language → pause, alert agent
- Agent can pause/resume anytime

### Message Generation

Claude generates messages using the prospect's specific data — not generic templates. Source-aware intros:

- **Expired:** "Hi Maria, I noticed your home at 4521 Desert Wind came off the market last month. The El Paso market has shifted since then — curious if you've reconsidered?"
- **FSBO:** "Hey John, I saw your listing on Elm St. Selling on your own takes a lot of work — would it help if I shared what homes in your area are actually closing at?"
- **High equity:** "Hi Sarah, I help homeowners in the Northeast area understand their options. With property values where they are, you might be surprised what your home is worth. Would a free valuation be helpful?"
- **Pre-foreclosure:** "Hi David, I work with homeowners exploring their options. If you're open to a conversation about what your home could sell for, I'd love to help — no pressure, just information."

Follow-up cadence (configurable):
- Day 1: Initial outreach
- Day 3: Follow-up #1 if no response
- Day 7: Follow-up #2 (different angle)
- Day 14: Final follow-up
- Day 30: Re-engagement (if still in nurture)

### Response Classification

Incoming replies matched by phone number. Claude classifies:

| Intent | Action |
|---|---|
| `interested` | Move to Appointment, alert agent |
| `price_curious` | Draft CMA/valuation offer |
| `not_interested` | Nurture queue (retry in 30 days) |
| `has_agent` | Archive, tag "has agent" |
| `wrong_number` | Archive, flag bad data |
| `angry_stop` | Archive immediately, add to DNC |
| `question` | Draft answer, alert agent to review |

---

## 5. UI — The Prospects Module

### URL: `/prospects`

### List View (default, mobile-first)

- Vertical list of prospect cards, sorted by score (highest first)
- Each card: owner name, address, score badge (color-coded), source tag, stage badge, last contact date
- Filter chips at top: stage selector (All | New | Outreach | Responded | etc.), source filter, score range
- Mobile swipe actions: right = approve outreach, left = archive
- Pull-to-refresh
- Tap card → full prospect detail page (full page, not slide-out)
- Toggle in toolbar: List | Board (board only visible on lg+ screens)

### Board View (desktop only, optional toggle)

- Kanban columns matching pipeline stages
- Drag-and-drop between stages
- Same card format as list view
- Only renders on large screens

### Finder View (`/prospects/find`)

- Search interface for discovering new prospects
- Search type tabs: Property Search | Expired | FSBO | Pre-foreclosure
- Criteria inputs per search type (zip, equity %, property type, etc.)
- Results table with select checkboxes
- "Add to Pipeline" button for selected results
- CSV upload button for bulk import

### Outreach Queue (`/prospects/outreach`)

- List of prospects in Outreach stage with drafted messages
- Each row: prospect name, message preview, Approve / Edit / Skip buttons
- "Approve All" for bulk sending
- Autopilot toggle (Elite tier): ON/OFF with status, daily stats (sent today, responses, appointments)
- Response inbox tab: incoming replies with AI-classified intent, agent can override

### Prospect Detail Page (`/prospects/[id]`)

- Header: owner name, address, prospect score, stage badge
- Property data card: estimated value, equity, ownership years, property type, sqft, bedrooms/bath
- Motivation signals: visual badges (Expired, FSBO, High Equity, Absentee, etc.)
- Contact info: phone, email (from skip trace)
- Outreach history: chronological list of messages sent + responses
- AI summary: Claude-generated brief on why this prospect is worth pursuing
- Actions: Send message, Add note, Move stage, Convert to contact, Create deal, Archive

### Jarvis Voice Actions (new actions added)

- `FIND_PROSPECTS` — "Find me expired listings in 79912"
- `GET_PROSPECT_STATS` — "How many prospects are in my outreach queue?"
- `APPROVE_OUTREACH` — "Approve all outreach for today"
- `TOGGLE_AUTOPILOT` — "Pause autopilot" / "Start autopilot"
- `PROSPECT_STATUS` — "What's the response rate this week?"

---

## 6. Database — Prospects Table

New table (not reusing contacts — prospects have property-level data that contacts don't):

```sql
create table public.prospects (
  id uuid primary key default uuid_generate_v4(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  agent_id uuid not null references public.users(id),

  -- Owner info
  owner_first_name text not null,
  owner_last_name text,
  owner_phone text,
  owner_email text,

  -- Property info
  property_address text not null,
  city text,
  state text,
  zip text,
  estimated_value numeric(12, 2),
  estimated_equity numeric(12, 2),
  equity_percent numeric(5, 2),
  ownership_years numeric(4, 1),
  property_type text, -- 'sfr', 'condo', 'multi', 'townhouse'
  bedrooms int,
  bathrooms numeric(3, 1),
  sqft int,
  year_built int,
  last_sale_date date,
  last_sale_price numeric(12, 2),

  -- Prospecting metadata
  source text not null check (source in ('expired', 'fsbo', 'pre_foreclosure', 'equity_search', 'absentee', 'manual', 'csv')),
  motivation_signals text[] default '{}',
  prospect_score int default 0 check (prospect_score >= 0 and prospect_score <= 100),
  stage text not null default 'new' check (stage in ('new', 'researching', 'outreach', 'responded', 'appointment', 'converting', 'archived')),

  -- Outreach tracking
  outreach_status text default 'pending' check (outreach_status in ('pending', 'drafted', 'approved', 'sent', 'replied', 'no_response')),
  outreach_count int not null default 0,
  last_outreach_at timestamptz,
  next_outreach_at timestamptz,
  response_intent text, -- AI classified: interested, not_interested, has_agent, wrong_number, etc.
  drafted_message text, -- current draft waiting for approval

  -- AI + enrichment
  ai_summary text,
  raw_property_data jsonb default '{}',
  external_data_id text,

  -- Conversion
  converted_contact_id uuid references public.contacts(id),
  converted_deal_id uuid references public.deals(id),

  -- DNC
  do_not_contact boolean not null default false,

  -- Timestamps
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index idx_prospects_org_stage on public.prospects(organization_id, stage);
create index idx_prospects_score on public.prospects(prospect_score desc);
create index idx_prospects_outreach on public.prospects(organization_id, outreach_status, next_outreach_at);
create index idx_prospects_source on public.prospects(organization_id, source);
```

RLS policy: organization isolation via `user_org_id()` (same pattern as all other tables).

### Prospect Outreach Log (separate table for message history)

```sql
create table public.prospect_outreach (
  id uuid primary key default uuid_generate_v4(),
  prospect_id uuid not null references public.prospects(id) on delete cascade,
  direction text not null check (direction in ('outbound', 'inbound')),
  channel text not null check (channel in ('text', 'email', 'call')),
  content text not null,
  status text not null default 'sent' check (status in ('drafted', 'approved', 'sent', 'delivered', 'failed', 'received')),
  response_intent text, -- AI classified (for inbound)
  sent_at timestamptz,
  created_at timestamptz not null default now()
);

create index idx_outreach_prospect on public.prospect_outreach(prospect_id, created_at desc);
```

---

## 7. Scope — What Ships Now vs. Later

### Ships Now (this spec)

- Prospects table + outreach log table (migration)
- TypeScript types for both tables
- Prospect CRUD layer (queries, actions, hooks)
- Prospects list page (`/prospects`) with filter chips, score badges, stage management
- Prospect detail page (`/prospects/[id]`) with property data, outreach history
- Manual prospect creation form
- CSV prospect import (reuse existing column mapping pattern)
- AI prospect scoring via Claude
- Outreach queue with draft/approve/send flow (uses existing Twilio integration)
- Response classification via Claude
- Jarvis voice actions for prospecting (5 new actions)
- Prospect-to-contact conversion
- Prospect-to-deal conversion

### Ships Later

- ATTOM / BatchData / PropStream API adapters (need user's API keys)
- FSBO web scraping cron job
- Autopilot mode (needs more guardrails, compliance review)
- Board/Kanban view (desktop-only, nice-to-have)
- Automated follow-up sequences (Day 1, 3, 7, 14 cadence)
- Response inbox with real-time reply detection
- MLS expired listing API integration

---

## 8. Success Criteria

1. Agent can manually add a prospect with property data → appears in pipeline list
2. Agent can CSV-import a list of 500 prospects → all scored by AI, sorted by score
3. Agent taps a prospect → sees property data, equity, motivation signals, AI summary
4. Agent views outreach queue → sees drafted messages, can approve/edit/skip
5. Approved messages send via Twilio (if connected) or create tasks (if not)
6. Agent says "Find me expired listings in 79912" → Jarvis creates a task (until data API connected) or runs a search
7. Prospect converts to contact + deal when ready
8. List view works perfectly on mobile — swipe actions, responsive cards
