# Prospecting Engine — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the Prospecting Engine — prospect discovery, AI scoring, pipeline management, outreach queue with draft/approve/send, response classification, and conversion to deals. Mobile-first list UI.

**Architecture:** New `prospects` and `prospect_outreach` tables. Prospect CRUD layer following existing patterns (queries, actions, hooks). AI scoring via Claude with prompt caching. Outreach queue uses existing Twilio integration. 5 new Jarvis voice actions. Mobile-first filterable list view with prospect detail page.

**Tech Stack:** Existing Next.js 16 + Supabase + Claude API + Twilio stack. No new dependencies.

**Builds on:** All previous phases. Spec: `docs/superpowers/specs/2026-04-15-prospecting-engine-design.md`

---

## File Structure

```
roi-plus/
├── supabase/migrations/
│   └── 00003_prospects.sql                    # prospects + prospect_outreach tables
├── types/
│   └── database.ts                            # Add prospects + prospect_outreach types
├── lib/
│   └── prospects/
│       ├── queries.ts                         # Fetch prospects, stats, outreach history
│       ├── actions.ts                         # CRUD, score, stage transitions, convert
│       ├── schemas.ts                         # Zod validation schemas
│       ├── scoring.ts                         # AI prospect scoring via Claude
│       └── outreach.ts                        # Draft messages, send, classify responses
├── hooks/
│   ├── use-prospects.ts                       # List, create, update hooks
│   └── use-prospect.ts                        # Single prospect + outreach history
├── app/
│   ├── (dashboard)/prospects/
│   │   ├── page.tsx                           # Prospect list (pipeline view)
│   │   ├── find/page.tsx                      # Finder — manual add + CSV import
│   │   ├── outreach/page.tsx                  # Outreach queue
│   │   └── [id]/page.tsx                      # Prospect detail
│   └── api/prospects/
│       ├── route.ts                           # GET list, POST create
│       ├── [id]/route.ts                      # GET one, PATCH update
│       ├── score/route.ts                     # POST batch score prospects
│       └── outreach/
│           ├── draft/route.ts                 # POST draft messages for queue
│           ├── send/route.ts                  # POST approve and send
│           └── classify/route.ts              # POST classify inbound response
├── components/modules/prospects/
│   ├── prospect-list.tsx                      # Filterable list view
│   ├── prospect-card.tsx                      # Single prospect card in list
│   ├── prospect-filters.tsx                   # Filter chips (stage, source, score)
│   ├── prospect-detail-header.tsx             # Property + owner info header
│   ├── prospect-property-card.tsx             # Property data display
│   ├── prospect-outreach-history.tsx          # Message timeline
│   ├── prospect-form.tsx                      # Manual add form
│   ├── outreach-queue.tsx                     # Queue with approve/edit/skip
│   ├── outreach-message-card.tsx              # Single drafted message card
│   └── prospect-score-badge.tsx               # Score display (0-100, color-coded)
└── lib/jarvis/handlers/
    └── prospect-handlers.ts                   # 5 new Jarvis actions
```

---

### Task 1: Database Migration + Types

**Files:**
- Create: `roi-plus/supabase/migrations/00003_prospects.sql`
- Modify: `roi-plus/types/database.ts`

- [ ] **Step 1: Create the prospects migration**

Create `roi-plus/supabase/migrations/00003_prospects.sql`:

```sql
-- Prospects table — potential sellers identified by the prospecting engine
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
  property_type text,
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
  response_intent text,
  drafted_message text,

  -- AI + enrichment
  ai_summary text,
  raw_property_data jsonb default '{}',
  external_data_id text,

  -- Conversion
  converted_contact_id uuid references public.contacts(id),
  converted_deal_id uuid references public.deals(id),

  -- DNC
  do_not_contact boolean not null default false,

  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index idx_prospects_org_stage on public.prospects(organization_id, stage);
create index idx_prospects_score on public.prospects(prospect_score desc);
create index idx_prospects_outreach on public.prospects(organization_id, outreach_status, next_outreach_at);
create index idx_prospects_source on public.prospects(organization_id, source);

-- Prospect outreach log
create table public.prospect_outreach (
  id uuid primary key default uuid_generate_v4(),
  prospect_id uuid not null references public.prospects(id) on delete cascade,
  direction text not null check (direction in ('outbound', 'inbound')),
  channel text not null check (channel in ('text', 'email', 'call')),
  content text not null,
  status text not null default 'sent' check (status in ('drafted', 'approved', 'sent', 'delivered', 'failed', 'received')),
  response_intent text,
  sent_at timestamptz,
  created_at timestamptz not null default now()
);

create index idx_outreach_prospect on public.prospect_outreach(prospect_id, created_at desc);

-- RLS
alter table public.prospects enable row level security;
alter table public.prospect_outreach enable row level security;

create policy "prospects_org_isolation" on public.prospects
  for all using (organization_id = public.user_org_id());

create policy "outreach_via_prospect" on public.prospect_outreach
  for all using (
    prospect_id in (select id from public.prospects where organization_id = public.user_org_id())
  );

-- Updated_at triggers
create trigger set_updated_at before update on public.prospects for each row execute function public.update_updated_at();
```

**IMPORTANT:** The user must run this SQL in the Supabase SQL Editor (same as the Phase 1 migration).

- [ ] **Step 2: Add TypeScript types for prospects and prospect_outreach**

Read `roi-plus/types/database.ts`. Add inside `Database.public.Tables`:

```typescript
prospects: {
  Relationships: [];
  Row: {
    id: string;
    organization_id: string;
    agent_id: string;
    owner_first_name: string;
    owner_last_name: string | null;
    owner_phone: string | null;
    owner_email: string | null;
    property_address: string;
    city: string | null;
    state: string | null;
    zip: string | null;
    estimated_value: number | null;
    estimated_equity: number | null;
    equity_percent: number | null;
    ownership_years: number | null;
    property_type: string | null;
    bedrooms: number | null;
    bathrooms: number | null;
    sqft: number | null;
    year_built: number | null;
    last_sale_date: string | null;
    last_sale_price: number | null;
    source: "expired" | "fsbo" | "pre_foreclosure" | "equity_search" | "absentee" | "manual" | "csv";
    motivation_signals: string[];
    prospect_score: number;
    stage: "new" | "researching" | "outreach" | "responded" | "appointment" | "converting" | "archived";
    outreach_status: "pending" | "drafted" | "approved" | "sent" | "replied" | "no_response" | null;
    outreach_count: number;
    last_outreach_at: string | null;
    next_outreach_at: string | null;
    response_intent: string | null;
    drafted_message: string | null;
    ai_summary: string | null;
    raw_property_data: Json | null;
    external_data_id: string | null;
    converted_contact_id: string | null;
    converted_deal_id: string | null;
    do_not_contact: boolean;
    created_at: string;
    updated_at: string;
  };
  Insert: {
    id?: string;
    organization_id: string;
    agent_id: string;
    owner_first_name: string;
    owner_last_name?: string | null;
    owner_phone?: string | null;
    owner_email?: string | null;
    property_address: string;
    city?: string | null;
    state?: string | null;
    zip?: string | null;
    estimated_value?: number | null;
    estimated_equity?: number | null;
    equity_percent?: number | null;
    ownership_years?: number | null;
    property_type?: string | null;
    bedrooms?: number | null;
    bathrooms?: number | null;
    sqft?: number | null;
    year_built?: number | null;
    last_sale_date?: string | null;
    last_sale_price?: number | null;
    source: "expired" | "fsbo" | "pre_foreclosure" | "equity_search" | "absentee" | "manual" | "csv";
    motivation_signals?: string[];
    prospect_score?: number;
    stage?: "new" | "researching" | "outreach" | "responded" | "appointment" | "converting" | "archived";
    outreach_status?: string | null;
    outreach_count?: number;
    last_outreach_at?: string | null;
    next_outreach_at?: string | null;
    response_intent?: string | null;
    drafted_message?: string | null;
    ai_summary?: string | null;
    raw_property_data?: Json | null;
    external_data_id?: string | null;
    converted_contact_id?: string | null;
    converted_deal_id?: string | null;
    do_not_contact?: boolean;
    created_at?: string;
    updated_at?: string;
  };
  Update: {
    owner_first_name?: string;
    owner_last_name?: string | null;
    owner_phone?: string | null;
    owner_email?: string | null;
    property_address?: string;
    city?: string | null;
    state?: string | null;
    zip?: string | null;
    estimated_value?: number | null;
    estimated_equity?: number | null;
    equity_percent?: number | null;
    ownership_years?: number | null;
    property_type?: string | null;
    source?: "expired" | "fsbo" | "pre_foreclosure" | "equity_search" | "absentee" | "manual" | "csv";
    motivation_signals?: string[];
    prospect_score?: number;
    stage?: "new" | "researching" | "outreach" | "responded" | "appointment" | "converting" | "archived";
    outreach_status?: string | null;
    outreach_count?: number;
    last_outreach_at?: string | null;
    next_outreach_at?: string | null;
    response_intent?: string | null;
    drafted_message?: string | null;
    ai_summary?: string | null;
    raw_property_data?: Json | null;
    converted_contact_id?: string | null;
    converted_deal_id?: string | null;
    do_not_contact?: boolean;
    updated_at?: string;
  };
};
prospect_outreach: {
  Relationships: [];
  Row: {
    id: string;
    prospect_id: string;
    direction: "outbound" | "inbound";
    channel: "text" | "email" | "call";
    content: string;
    status: "drafted" | "approved" | "sent" | "delivered" | "failed" | "received";
    response_intent: string | null;
    sent_at: string | null;
    created_at: string;
  };
  Insert: {
    id?: string;
    prospect_id: string;
    direction: "outbound" | "inbound";
    channel: "text" | "email" | "call";
    content: string;
    status?: "drafted" | "approved" | "sent" | "delivered" | "failed" | "received";
    response_intent?: string | null;
    sent_at?: string | null;
    created_at?: string;
  };
  Update: {
    status?: "drafted" | "approved" | "sent" | "delivered" | "failed" | "received";
    response_intent?: string | null;
    sent_at?: string | null;
  };
};
```

- [ ] **Step 3: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 4: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/supabase/migrations/00003_prospects.sql roi-plus/types/database.ts
git commit -m "feat: add prospects and prospect_outreach tables with TypeScript types"
```

---

### Task 2: Prospect Schemas + Data Layer

**Files:**
- Create: `roi-plus/lib/prospects/schemas.ts`
- Create: `roi-plus/lib/prospects/queries.ts`
- Create: `roi-plus/lib/prospects/actions.ts`
- Create: `roi-plus/hooks/use-prospects.ts`
- Create: `roi-plus/hooks/use-prospect.ts`

- [ ] **Step 1: Create Zod schemas**

Create `roi-plus/lib/prospects/schemas.ts`:

```typescript
import { z } from "zod";

export const prospectSourceEnum = z.enum(["expired", "fsbo", "pre_foreclosure", "equity_search", "absentee", "manual", "csv"]);
export const prospectStageEnum = z.enum(["new", "researching", "outreach", "responded", "appointment", "converting", "archived"]);

export const createProspectSchema = z.object({
  owner_first_name: z.string().min(1, "Owner name is required"),
  owner_last_name: z.string().optional(),
  owner_phone: z.string().optional(),
  owner_email: z.string().email().optional().or(z.literal("")),
  property_address: z.string().min(1, "Property address is required"),
  city: z.string().optional(),
  state: z.string().optional(),
  zip: z.string().optional(),
  estimated_value: z.coerce.number().positive().optional(),
  estimated_equity: z.coerce.number().optional(),
  equity_percent: z.coerce.number().min(0).max(100).optional(),
  ownership_years: z.coerce.number().nonnegative().optional(),
  property_type: z.string().optional(),
  source: prospectSourceEnum,
  motivation_signals: z.array(z.string()).default([]),
});

export type CreateProspectInput = z.infer<typeof createProspectSchema>;

export const updateProspectSchema = z.object({
  stage: prospectStageEnum.optional(),
  prospect_score: z.number().min(0).max(100).optional(),
  outreach_status: z.string().optional(),
  response_intent: z.string().optional(),
  do_not_contact: z.boolean().optional(),
  owner_phone: z.string().optional(),
  owner_email: z.string().optional(),
  drafted_message: z.string().optional(),
  ai_summary: z.string().optional(),
});

export type UpdateProspectInput = z.infer<typeof updateProspectSchema>;
```

- [ ] **Step 2: Create queries**

Create `roi-plus/lib/prospects/queries.ts`:

```typescript
import { createClient } from "@/lib/supabase/client";

export async function fetchProspects(filters?: {
  stage?: string;
  source?: string;
  minScore?: number;
  search?: string;
}) {
  const supabase = createClient();

  let query = supabase
    .from("prospects")
    .select("*")
    .order("prospect_score", { ascending: false });

  if (filters?.stage && filters.stage !== "all") {
    query = query.eq("stage", filters.stage as any);
  }
  if (filters?.source && filters.source !== "all") {
    query = query.eq("source", filters.source as any);
  }
  if (filters?.minScore) {
    query = query.gte("prospect_score", filters.minScore);
  }
  if (filters?.search) {
    query = query.or(
      `owner_first_name.ilike.%${filters.search}%,owner_last_name.ilike.%${filters.search}%,property_address.ilike.%${filters.search}%`
    );
  }

  const { data, error } = await query.limit(200);
  if (error) throw error;
  return data;
}

export async function fetchProspect(id: string) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("prospects")
    .select("*")
    .eq("id", id)
    .single();
  if (error) throw error;
  return data;
}

export async function fetchProspectOutreach(prospectId: string) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("prospect_outreach")
    .select("*")
    .eq("prospect_id", prospectId)
    .order("created_at", { ascending: false });
  if (error) throw error;
  return data;
}

export async function fetchOutreachQueue() {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("prospects")
    .select("*")
    .eq("stage", "outreach")
    .in("outreach_status", ["drafted", "approved"])
    .order("prospect_score", { ascending: false });
  if (error) throw error;
  return data;
}

export async function fetchProspectStats() {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("prospects")
    .select("stage, outreach_status, prospect_score");
  if (error) throw error;

  const total = data?.length ?? 0;
  const byStage = (data ?? []).reduce((acc, p) => {
    acc[p.stage] = (acc[p.stage] ?? 0) + 1;
    return acc;
  }, {} as Record<string, number>);
  const inQueue = (data ?? []).filter(
    (p) => p.stage === "outreach" && (p.outreach_status === "drafted" || p.outreach_status === "approved")
  ).length;
  const avgScore = total > 0
    ? Math.round((data ?? []).reduce((sum, p) => sum + (p.prospect_score ?? 0), 0) / total)
    : 0;

  return { total, byStage, inQueue, avgScore };
}
```

- [ ] **Step 3: Create actions**

Create `roi-plus/lib/prospects/actions.ts`:

```typescript
import { createClient } from "@/lib/supabase/client";
import type { CreateProspectInput, UpdateProspectInput } from "@/lib/prospects/schemas";

export async function createProspect(
  input: CreateProspectInput,
  agentId: string,
  organizationId: string
) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("prospects")
    .insert({
      organization_id: organizationId,
      agent_id: agentId,
      ...input,
      owner_email: input.owner_email || null,
    } as any)
    .select()
    .single();
  if (error) throw error;
  return data;
}

export async function updateProspect(id: string, input: UpdateProspectInput) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("prospects")
    .update(input as any)
    .eq("id", id)
    .select()
    .single();
  if (error) throw error;
  return data;
}

export async function moveProspectStage(id: string, stage: string) {
  return updateProspect(id, { stage: stage as any });
}

export async function archiveProspect(id: string) {
  return updateProspect(id, { stage: "archived" as any });
}

export async function convertProspectToContact(
  prospectId: string,
  organizationId: string
) {
  const supabase = createClient();

  // Get prospect
  const { data: prospect } = await supabase
    .from("prospects")
    .select("*")
    .eq("id", prospectId)
    .single();

  if (!prospect) throw new Error("Prospect not found");

  // Create contact from prospect
  const { data: contact, error: contactError } = await supabase
    .from("contacts")
    .insert({
      organization_id: organizationId,
      first_name: prospect.owner_first_name,
      last_name: prospect.owner_last_name,
      email: prospect.owner_email,
      phone: prospect.owner_phone,
      type: "lead",
      source: prospect.source === "expired" ? "expired" : prospect.source === "fsbo" ? "fsbo" : "manual",
      stage: "hot",
      tags: prospect.motivation_signals ?? [],
      ai_summary: prospect.ai_summary,
    } as any)
    .select()
    .single();

  if (contactError) throw contactError;

  // Link prospect to contact
  await supabase
    .from("prospects")
    .update({
      stage: "converting",
      converted_contact_id: contact.id,
    } as any)
    .eq("id", prospectId);

  return contact;
}

export async function approveOutreach(prospectId: string) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("prospects")
    .update({ outreach_status: "approved" } as any)
    .eq("id", prospectId)
    .select()
    .single();
  if (error) throw error;
  return data;
}

export async function bulkImportProspects(
  prospects: CreateProspectInput[],
  agentId: string,
  organizationId: string
) {
  const supabase = createClient();
  const rows = prospects.map((p) => ({
    organization_id: organizationId,
    agent_id: agentId,
    ...p,
    owner_email: p.owner_email || null,
  }));

  const batchSize = 50;
  let created = 0;

  for (let i = 0; i < rows.length; i += batchSize) {
    const batch = rows.slice(i, i + batchSize);
    const { error } = await supabase.from("prospects").insert(batch as any);
    if (!error) created += batch.length;
  }

  return { created, total: rows.length };
}
```

- [ ] **Step 4: Create hooks**

Create `roi-plus/hooks/use-prospects.ts`:

```typescript
"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchProspects, fetchOutreachQueue, fetchProspectStats } from "@/lib/prospects/queries";
import { createProspect, updateProspect, archiveProspect, approveOutreach, convertProspectToContact } from "@/lib/prospects/actions";
import { useAuth } from "@/components/providers/auth-provider";
import { useUser } from "@/hooks/use-user";
import { toast } from "sonner";
import type { CreateProspectInput, UpdateProspectInput } from "@/lib/prospects/schemas";

export function useProspects(filters?: { stage?: string; source?: string; minScore?: number; search?: string }) {
  return useQuery({
    queryKey: ["prospects", filters],
    queryFn: () => fetchProspects(filters),
  });
}

export function useOutreachQueue() {
  return useQuery({
    queryKey: ["prospects", "outreach-queue"],
    queryFn: fetchOutreachQueue,
  });
}

export function useProspectStats() {
  return useQuery({
    queryKey: ["prospects", "stats"],
    queryFn: fetchProspectStats,
  });
}

export function useCreateProspect() {
  const qc = useQueryClient();
  const { user } = useAuth();
  const { data: profile } = useUser();
  return useMutation({
    mutationFn: (input: CreateProspectInput) => {
      if (!user?.id || !profile?.organization_id) throw new Error("Not authenticated");
      return createProspect(input, user.id, profile.organization_id);
    },
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["prospects"] }); toast.success("Prospect added"); },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useUpdateProspect() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, input }: { id: string; input: UpdateProspectInput }) => updateProspect(id, input),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["prospects"] }); },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useArchiveProspect() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => archiveProspect(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["prospects"] }); toast.success("Prospect archived"); },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useApproveOutreach() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => approveOutreach(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["prospects"] }); toast.success("Outreach approved"); },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useConvertProspect() {
  const qc = useQueryClient();
  const { data: profile } = useUser();
  return useMutation({
    mutationFn: (prospectId: string) => {
      if (!profile?.organization_id) throw new Error("Not authenticated");
      return convertProspectToContact(prospectId, profile.organization_id);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["prospects"] });
      qc.invalidateQueries({ queryKey: ["contacts"] });
      toast.success("Prospect converted to contact");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}
```

Create `roi-plus/hooks/use-prospect.ts`:

```typescript
"use client";

import { useQuery } from "@tanstack/react-query";
import { fetchProspect, fetchProspectOutreach } from "@/lib/prospects/queries";

export function useProspect(id: string) {
  return useQuery({
    queryKey: ["prospect", id],
    queryFn: () => fetchProspect(id),
    enabled: !!id,
  });
}

export function useProspectOutreach(prospectId: string) {
  return useQuery({
    queryKey: ["prospect-outreach", prospectId],
    queryFn: () => fetchProspectOutreach(prospectId),
    enabled: !!prospectId,
  });
}
```

- [ ] **Step 5: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 6: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/lib/prospects/ roi-plus/hooks/use-prospects.ts roi-plus/hooks/use-prospect.ts
git commit -m "feat: add prospect data layer — schemas, queries, actions, and hooks"
```

---

### Task 3: AI Prospect Scoring + Outreach Drafting

**Files:**
- Create: `roi-plus/lib/prospects/scoring.ts`
- Create: `roi-plus/lib/prospects/outreach.ts`

- [ ] **Step 1: Create the AI scoring module**

Create `roi-plus/lib/prospects/scoring.ts`:

```typescript
import { generateStructuredResponse } from "@/lib/jarvis/client";

const SCORING_PROMPT = `You are a real estate prospect scoring engine. Score each prospect 0-100 based on their likelihood of selling their home.

SCORING SIGNALS AND WEIGHTS:
- High equity (70%+): +25 — equity = motivation to sell and cash out
- Long ownership (10+ years): +15 — sitting on appreciation, possible life change
- Expired listing (last 90 days): +30 — already tried to sell, highly motivated
- FSBO: +20 — wants to sell, needs professional help
- Pre-foreclosure: +25 — distressed, urgent motivation
- Absentee owner: +15 — not living there, burden property
- Vacant property: +10 — carrying costs with no use
- Property value in typical range ($150K-$500K): +10 — mainstream market

For each prospect, return:
{
  "id": "prospect id",
  "score": 0-100,
  "summary": "1-2 sentence AI summary of why this prospect is worth pursuing (or not)"
}

Return a JSON array. Only use data provided — never invent signals.
Return ONLY valid JSON.`;

interface ProspectForScoring {
  id: string;
  owner_first_name: string;
  owner_last_name: string | null;
  property_address: string;
  estimated_value: number | null;
  equity_percent: number | null;
  ownership_years: number | null;
  source: string;
  motivation_signals: string[];
}

interface ScoredProspect {
  id: string;
  score: number;
  summary: string;
}

export async function scoreProspects(
  prospects: ProspectForScoring[]
): Promise<ScoredProspect[]> {
  if (prospects.length === 0) return [];

  // Batch in groups of 20 to stay within token limits
  const batchSize = 20;
  const results: ScoredProspect[] = [];

  for (let i = 0; i < prospects.length; i += batchSize) {
    const batch = prospects.slice(i, i + batchSize);

    try {
      const { result } = await generateStructuredResponse<ScoredProspect[]>(
        SCORING_PROMPT,
        JSON.stringify(batch),
        { model: "claude-haiku-4-5-20251001", maxTokens: 1024 }
      );
      results.push(...result);
    } catch (error) {
      console.error("Scoring batch failed:", error);
      // Fallback: assign basic scores based on signals
      for (const p of batch) {
        let score = 10;
        if (p.source === "expired") score += 30;
        if (p.source === "fsbo") score += 20;
        if (p.source === "pre_foreclosure") score += 25;
        if ((p.equity_percent ?? 0) > 70) score += 25;
        if ((p.ownership_years ?? 0) > 10) score += 15;
        if (p.motivation_signals.includes("absentee")) score += 15;
        results.push({ id: p.id, score: Math.min(score, 100), summary: "Scored by signal analysis (AI unavailable)" });
      }
    }
  }

  return results;
}
```

- [ ] **Step 2: Create the outreach module**

Create `roi-plus/lib/prospects/outreach.ts`:

```typescript
import { generateStructuredResponse } from "@/lib/jarvis/client";
import { sendSMS } from "@/lib/messaging/twilio";

const DRAFT_PROMPT = `You are a real estate agent's AI assistant. Draft a personalized prospecting text message to a homeowner who may want to sell their home.

RULES:
- Keep it under 160 characters (SMS limit)
- Be professional but warm and casual
- Reference specific details about their property or situation
- Use NEPQ-style questioning (curiosity-driven, not pushy)
- Include the agent's name
- Never say "I'm an AI" — you are texting on behalf of the agent
- End with a soft question to invite a response

RESPOND WITH ONLY THE MESSAGE TEXT — no JSON, no explanation, just the message.`;

const CLASSIFY_PROMPT = `Classify this text message response from a real estate prospect. Return a JSON object:

{
  "intent": "interested" | "price_curious" | "not_interested" | "has_agent" | "wrong_number" | "angry_stop" | "question" | "unclear",
  "should_respond": true/false,
  "suggested_response": "A brief follow-up message if should_respond is true, otherwise null"
}

Return ONLY valid JSON.`;

export async function draftOutreachMessage(
  prospect: {
    owner_first_name: string;
    property_address: string;
    source: string;
    motivation_signals: string[];
    equity_percent: number | null;
    estimated_value: number | null;
  },
  agentName: string
): Promise<string> {
  try {
    const context = `Prospect: ${prospect.owner_first_name}, Property: ${prospect.property_address}, Source: ${prospect.source}, Signals: ${prospect.motivation_signals.join(", ")}, Equity: ${prospect.equity_percent ?? "unknown"}%, Value: ${prospect.estimated_value ? `$${prospect.estimated_value.toLocaleString()}` : "unknown"}, Agent name: ${agentName}`;

    const { result } = await generateStructuredResponse<string>(
      DRAFT_PROMPT,
      context,
      { model: "claude-haiku-4-5-20251001", maxTokens: 256 }
    );

    return typeof result === "string" ? result : String(result);
  } catch {
    // Fallback template
    return `Hi ${prospect.owner_first_name}, this is ${agentName}. I help homeowners in your area understand their options. Would a free home valuation be helpful?`;
  }
}

export async function classifyResponse(
  inboundMessage: string,
  prospectContext: string
): Promise<{ intent: string; should_respond: boolean; suggested_response: string | null }> {
  try {
    const { result } = await generateStructuredResponse<{
      intent: string;
      should_respond: boolean;
      suggested_response: string | null;
    }>(
      CLASSIFY_PROMPT,
      `Prospect context: ${prospectContext}\n\nTheir response: "${inboundMessage}"`,
      { model: "claude-haiku-4-5-20251001", maxTokens: 256 }
    );
    return result;
  } catch {
    return { intent: "unclear", should_respond: false, suggested_response: null };
  }
}

export async function sendProspectOutreach(
  organizationId: string,
  phone: string,
  message: string
): Promise<{ success: boolean; message: string }> {
  return sendSMS(organizationId, phone, message);
}
```

- [ ] **Step 3: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 4: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/lib/prospects/scoring.ts roi-plus/lib/prospects/outreach.ts
git commit -m "feat: add AI prospect scoring and outreach message drafting"
```

---

### Task 4: Prospect Score Badge + Card + Filters + List

**Files:**
- Create: `roi-plus/components/modules/prospects/prospect-score-badge.tsx`
- Create: `roi-plus/components/modules/prospects/prospect-card.tsx`
- Create: `roi-plus/components/modules/prospects/prospect-filters.tsx`
- Create: `roi-plus/components/modules/prospects/prospect-list.tsx`

- [ ] **Step 1: Create the score badge**

Create `roi-plus/components/modules/prospects/prospect-score-badge.tsx`:

```typescript
import { cn } from "@/lib/utils";

interface ProspectScoreBadgeProps {
  score: number;
  size?: "sm" | "md";
}

export function ProspectScoreBadge({ score, size = "sm" }: ProspectScoreBadgeProps) {
  const color =
    score >= 80 ? "bg-success/15 text-success" :
    score >= 50 ? "bg-warning/15 text-warning" :
    score >= 20 ? "bg-muted text-muted-foreground" :
    "bg-destructive/15 text-destructive";

  return (
    <span className={cn(
      "inline-flex items-center justify-center rounded-full font-semibold",
      color,
      size === "sm" ? "h-7 w-7 text-xs" : "h-9 w-9 text-sm"
    )}>
      {score}
    </span>
  );
}
```

- [ ] **Step 2: Create the prospect card**

Create `roi-plus/components/modules/prospects/prospect-card.tsx`:

```typescript
"use client";

import { useRouter } from "next/navigation";
import { ProspectScoreBadge } from "@/components/modules/prospects/prospect-score-badge";
import { Badge } from "@/components/ui/badge";
import { MapPin, Clock } from "lucide-react";

interface ProspectCardProps {
  prospect: {
    id: string;
    owner_first_name: string;
    owner_last_name: string | null;
    property_address: string;
    city: string | null;
    state: string | null;
    prospect_score: number;
    source: string;
    stage: string;
    motivation_signals: string[];
    estimated_value: number | null;
    equity_percent: number | null;
    last_outreach_at: string | null;
    outreach_count: number;
  };
}

const sourceLabels: Record<string, string> = {
  expired: "Expired",
  fsbo: "FSBO",
  pre_foreclosure: "Pre-Foreclosure",
  equity_search: "High Equity",
  absentee: "Absentee",
  manual: "Manual",
  csv: "Import",
};

export function ProspectCard({ prospect }: ProspectCardProps) {
  const router = useRouter();

  return (
    <button
      onClick={() => router.push(`/prospects/${prospect.id}`)}
      className="flex w-full items-center gap-3 rounded-lg border p-3 text-left transition-colors hover:bg-muted/30"
    >
      <ProspectScoreBadge score={prospect.prospect_score} />

      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2">
          <span className="text-sm font-medium truncate">
            {prospect.owner_first_name} {prospect.owner_last_name ?? ""}
          </span>
          <Badge variant="outline" className="text-[10px] shrink-0">
            {sourceLabels[prospect.source] ?? prospect.source}
          </Badge>
        </div>
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <MapPin className="h-3 w-3 shrink-0" />
          <span className="truncate">{prospect.property_address}</span>
          {prospect.city && <span className="shrink-0">{prospect.city}, {prospect.state}</span>}
        </div>
        <div className="mt-0.5 flex items-center gap-2 text-[10px] text-muted-foreground">
          {prospect.estimated_value && (
            <span>${(prospect.estimated_value / 1000).toFixed(0)}K</span>
          )}
          {prospect.equity_percent && (
            <span>{prospect.equity_percent}% equity</span>
          )}
          {prospect.outreach_count > 0 && (
            <span className="flex items-center gap-0.5">
              <Clock className="h-2.5 w-2.5" />
              {prospect.outreach_count}x contacted
            </span>
          )}
        </div>
      </div>

      <Badge variant="outline" className="text-[10px] capitalize shrink-0">
        {prospect.stage}
      </Badge>
    </button>
  );
}
```

- [ ] **Step 3: Create the filters**

Create `roi-plus/components/modules/prospects/prospect-filters.tsx`:

```typescript
"use client";

import { cn } from "@/lib/utils";

interface ProspectFiltersProps {
  stage: string;
  source: string;
  onStageChange: (stage: string) => void;
  onSourceChange: (source: string) => void;
}

const stages = [
  { value: "all", label: "All" },
  { value: "new", label: "New" },
  { value: "outreach", label: "Outreach" },
  { value: "responded", label: "Responded" },
  { value: "appointment", label: "Appointment" },
  { value: "converting", label: "Converting" },
];

const sources = [
  { value: "all", label: "All Sources" },
  { value: "expired", label: "Expired" },
  { value: "fsbo", label: "FSBO" },
  { value: "pre_foreclosure", label: "Pre-Foreclosure" },
  { value: "equity_search", label: "High Equity" },
  { value: "absentee", label: "Absentee" },
  { value: "csv", label: "Imported" },
];

export function ProspectFilters({ stage, source, onStageChange, onSourceChange }: ProspectFiltersProps) {
  return (
    <div className="space-y-2">
      {/* Stage chips */}
      <div className="flex flex-wrap gap-1.5">
        {stages.map((s) => (
          <button
            key={s.value}
            onClick={() => onStageChange(s.value)}
            className={cn(
              "rounded-full px-3 py-1 text-xs font-medium transition-colors",
              stage === s.value
                ? "bg-primary text-primary-foreground"
                : "bg-muted text-muted-foreground hover:bg-accent"
            )}
          >
            {s.label}
          </button>
        ))}
      </div>

      {/* Source filter */}
      <div className="flex flex-wrap gap-1.5">
        {sources.map((s) => (
          <button
            key={s.value}
            onClick={() => onSourceChange(s.value)}
            className={cn(
              "rounded-full px-2.5 py-0.5 text-[10px] font-medium transition-colors",
              source === s.value
                ? "bg-secondary text-secondary-foreground ring-1 ring-border"
                : "text-muted-foreground hover:bg-muted"
            )}
          >
            {s.label}
          </button>
        ))}
      </div>
    </div>
  );
}
```

- [ ] **Step 4: Create the prospect list**

Create `roi-plus/components/modules/prospects/prospect-list.tsx`:

```typescript
"use client";

import { useState } from "react";
import { useProspects } from "@/hooks/use-prospects";
import { ProspectCard } from "@/components/modules/prospects/prospect-card";
import { ProspectFilters } from "@/components/modules/prospects/prospect-filters";
import { Skeleton } from "@/components/ui/skeleton";
import { Input } from "@/components/ui/input";
import { Search, Users } from "lucide-react";

export function ProspectList() {
  const [stage, setStage] = useState("all");
  const [source, setSource] = useState("all");
  const [search, setSearch] = useState("");

  const { data: prospects, isLoading } = useProspects({
    stage: stage !== "all" ? stage : undefined,
    source: source !== "all" ? source : undefined,
    search: search || undefined,
  });

  return (
    <div className="space-y-4">
      {/* Search */}
      <div className="relative">
        <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
        <Input
          placeholder="Search by name or address..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="pl-9"
        />
      </div>

      {/* Filters */}
      <ProspectFilters
        stage={stage}
        source={source}
        onStageChange={setStage}
        onSourceChange={setSource}
      />

      {/* List */}
      {isLoading ? (
        <div className="space-y-2">
          {Array.from({ length: 8 }).map((_, i) => (
            <Skeleton key={i} className="h-20 w-full rounded-lg" />
          ))}
        </div>
      ) : !prospects || prospects.length === 0 ? (
        <div className="flex min-h-[300px] flex-col items-center justify-center rounded-lg border border-dashed">
          <Users className="mb-3 h-10 w-10 text-muted-foreground/30" />
          <p className="text-sm font-medium text-muted-foreground">No prospects found</p>
          <p className="mt-1 text-xs text-muted-foreground/60">
            Add prospects manually, import a CSV, or connect a data source.
          </p>
        </div>
      ) : (
        <div className="space-y-1.5">
          <p className="text-xs text-muted-foreground">{prospects.length} prospects</p>
          {prospects.map((prospect: any) => (
            <ProspectCard key={prospect.id} prospect={prospect} />
          ))}
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 5: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 6: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/components/modules/prospects/
git commit -m "feat: add prospect UI components — score badge, card, filters, and list"
```

---

### Task 5: Prospect Pages (List, Finder, Detail, Outreach Queue)

**Files:**
- Create: `roi-plus/app/(dashboard)/prospects/page.tsx`
- Create: `roi-plus/app/(dashboard)/prospects/find/page.tsx`
- Create: `roi-plus/app/(dashboard)/prospects/outreach/page.tsx`
- Create: `roi-plus/app/(dashboard)/prospects/[id]/page.tsx`
- Create: `roi-plus/components/modules/prospects/prospect-form.tsx`
- Create: `roi-plus/components/modules/prospects/prospect-detail-header.tsx`
- Create: `roi-plus/components/modules/prospects/prospect-property-card.tsx`
- Create: `roi-plus/components/modules/prospects/prospect-outreach-history.tsx`
- Create: `roi-plus/components/modules/prospects/outreach-queue.tsx`
- Create: `roi-plus/components/modules/prospects/outreach-message-card.tsx`
- Modify: `roi-plus/components/layout/sidebar.tsx` — enable the Prospects nav item

This is a large task. The implementer should read the spec at `docs/superpowers/specs/2026-04-15-prospecting-engine-design.md` for UI details. Key requirements:

**Prospects page (`/prospects`):**
- Renders `<ProspectList />` from Task 4
- Header with title + "Add Prospect" and "Import CSV" buttons linking to `/prospects/find`
- Tab bar: Pipeline | Outreach Queue

**Finder page (`/prospects/find`):**
- Manual prospect creation form (owner name, property address, source, motivation signals)
- CSV import section (reuse the CSV import pattern from settings)

**Detail page (`/prospects/[id]`):**
- Header: owner name, address, score badge, stage badge, source tag
- Property data card: value, equity, ownership years, sqft, beds/baths, year built
- Motivation signals as colored badges
- AI summary
- Outreach history: timeline of sent messages + responses
- Action buttons: Send message, Move stage, Convert to contact, Archive

**Outreach queue page (`/prospects/outreach`):**
- List of prospects with drafted messages
- Each card: prospect info + message preview + Approve/Edit/Skip buttons
- "Approve All" bulk action

**Sidebar update:**
- Enable the Prospects nav item (currently `enabled: false`)

The implementer should create all components following the patterns established in deal components (card, detail header, etc.) and using the hooks from Task 2.

- [ ] **Step 1: Create all prospect page and component files**

Create all 10 component files and 4 page files listed above. The implementer should read existing deal components for patterns.

- [ ] **Step 2: Enable Prospects in sidebar**

Read `roi-plus/components/layout/sidebar.tsx`. Find the Prospects nav item and change `enabled: false` to `enabled: true`.

- [ ] **Step 3: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 4: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/app/\(dashboard\)/prospects/ roi-plus/components/modules/prospects/ roi-plus/components/layout/sidebar.tsx
git commit -m "feat: add prospect pages — pipeline list, finder, outreach queue, and detail view"
```

---

### Task 6: Jarvis Prospect Handlers + Voice Prompt Update

**Files:**
- Create: `roi-plus/lib/jarvis/handlers/prospect-handlers.ts`
- Modify: `roi-plus/lib/jarvis/action-executor.ts` — register prospect handlers
- Modify: `roi-plus/lib/jarvis/voice-prompts.ts` — add prospect actions

- [ ] **Step 1: Create prospect handlers**

Create `roi-plus/lib/jarvis/handlers/prospect-handlers.ts`:

```typescript
import type { ActionHandler } from "@/lib/jarvis/action-types";
import { registerAction } from "@/lib/jarvis/action-executor";

const handleFindProspects: ActionHandler = async (data, context) => {
  // For now, create a task since data API adapters aren't connected yet
  const searchType = (data.search_type as string) ?? "general";
  const criteria = (data.criteria as string) ?? (data.zip as string) ?? "";

  await context.supabase.from("tasks").insert({
    organization_id: context.organizationId,
    user_id: context.userId,
    title: `Find prospects: ${searchType} in ${criteria}`,
    description: `Jarvis search request: ${searchType} prospects${criteria ? ` in ${criteria}` : ""}. Go to Prospects → Find to import a list or connect a data source.`,
    source: "jarvis",
  } as any);

  return {
    success: true,
    message: `I've added a task to find ${searchType} prospects${criteria ? ` in ${criteria}` : ""}. Head to the Prospects section to import a list or run a search when a data source is connected.`,
  };
};

const handleGetProspectStats: ActionHandler = async (data, context) => {
  const { data: prospects } = await context.supabase
    .from("prospects")
    .select("stage, outreach_status, prospect_score")
    .eq("organization_id", context.organizationId);

  if (!prospects || prospects.length === 0) {
    return { success: true, message: "No prospects in your pipeline yet. Go to Prospects → Find to add some." };
  }

  const total = prospects.length;
  const inOutreach = prospects.filter((p) => p.stage === "outreach").length;
  const responded = prospects.filter((p) => p.stage === "responded").length;
  const appointments = prospects.filter((p) => p.stage === "appointment").length;
  const drafted = prospects.filter((p) => p.outreach_status === "drafted").length;

  return {
    success: true,
    message: `Pipeline: ${total} total prospects. ${inOutreach} in outreach, ${drafted} with drafts ready. ${responded} responded, ${appointments} at appointment stage.`,
  };
};

const handleApproveOutreach: ActionHandler = async (data, context) => {
  const { data: queue } = await context.supabase
    .from("prospects")
    .select("id, owner_first_name")
    .eq("organization_id", context.organizationId)
    .eq("stage", "outreach")
    .eq("outreach_status", "drafted");

  if (!queue || queue.length === 0) {
    return { success: true, message: "No messages in the outreach queue to approve." };
  }

  await context.supabase
    .from("prospects")
    .update({ outreach_status: "approved" } as any)
    .eq("organization_id", context.organizationId)
    .eq("stage", "outreach")
    .eq("outreach_status", "drafted");

  return {
    success: true,
    message: `Approved outreach for ${queue.length} prospects. Messages will send via your connected channels.`,
  };
};

const handleToggleAutopilot: ActionHandler = async (data) => {
  const action = (data.action as string) ?? "status";

  if (action === "start" || action === "on") {
    return { success: true, message: "Autopilot mode is an Elite tier feature. It's coming soon — for now, use the outreach queue to approve messages manually." };
  }
  if (action === "stop" || action === "off" || action === "pause") {
    return { success: true, message: "Autopilot is not currently running." };
  }

  return { success: true, message: "Autopilot is not active. It's an upcoming Elite tier feature for fully autonomous prospecting." };
};

const handleProspectStatus: ActionHandler = async (data, context) => {
  // Quick stats on outreach performance
  const { data: outreach } = await context.supabase
    .from("prospect_outreach")
    .select("direction, status, response_intent, created_at")
    .order("created_at", { ascending: false })
    .limit(100);

  if (!outreach || outreach.length === 0) {
    return { success: true, message: "No outreach activity yet. Add prospects and approve outreach to get started." };
  }

  const sent = outreach.filter((o) => o.direction === "outbound").length;
  const received = outreach.filter((o) => o.direction === "inbound").length;
  const responseRate = sent > 0 ? Math.round((received / sent) * 100) : 0;
  const interested = outreach.filter((o) => o.response_intent === "interested").length;

  return {
    success: true,
    message: `Outreach stats: ${sent} messages sent, ${received} responses (${responseRate}% response rate). ${interested} expressed interest.`,
  };
};

export function registerProspectHandlers(): void {
  registerAction("FIND_PROSPECTS", handleFindProspects);
  registerAction("GET_PROSPECT_STATS", handleGetProspectStats);
  registerAction("APPROVE_OUTREACH", handleApproveOutreach);
  registerAction("TOGGLE_AUTOPILOT", handleToggleAutopilot);
  registerAction("PROSPECT_STATUS", handleProspectStatus);
}
```

- [ ] **Step 2: Register handlers in action executor**

Read and modify `roi-plus/lib/jarvis/action-executor.ts`. Add:

```typescript
import { registerProspectHandlers } from "@/lib/jarvis/handlers/prospect-handlers";
registerProspectHandlers();
```

- [ ] **Step 3: Update voice prompts**

Read and modify `roi-plus/lib/jarvis/voice-prompts.ts`. Add to the ACTION_DEFINITIONS string, after the INTELLIGENCE section:

```
PROSPECTING:
- FIND_PROSPECTS: Find new prospects. Required: search_type (expired/fsbo/pre_foreclosure/equity), criteria or zip code. Creates a task until data API is connected.
- GET_PROSPECT_STATS: Get pipeline stats (total, by stage, outreach queue size).
- APPROVE_OUTREACH: Approve all drafted outreach messages. Bulk approves the queue.
- TOGGLE_AUTOPILOT: Start or pause autopilot mode. Required: action (start/stop/status). Note: Autopilot is an upcoming Elite feature.
- PROSPECT_STATUS: Get outreach performance stats (sent, responses, response rate).
```

- [ ] **Step 4: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 5: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/lib/jarvis/handlers/prospect-handlers.ts roi-plus/lib/jarvis/action-executor.ts roi-plus/lib/jarvis/voice-prompts.ts
git commit -m "feat: add 5 Jarvis prospect actions and update voice prompt"
```

---

### Task 7: Scoring + Outreach API Routes

**Files:**
- Create: `roi-plus/app/api/prospects/score/route.ts`
- Create: `roi-plus/app/api/prospects/outreach/draft/route.ts`
- Create: `roi-plus/app/api/prospects/outreach/send/route.ts`

- [ ] **Step 1: Create the scoring API**

Create `roi-plus/app/api/prospects/score/route.ts`:

```typescript
import { NextResponse } from "next/server";
import { createServerSupabaseClient, createServiceRoleClient } from "@/lib/supabase/server";
import { scoreProspects } from "@/lib/prospects/scoring";

export async function POST(request: Request) {
  const supabase = await createServerSupabaseClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const { data: profile } = await supabase.from("users").select("organization_id").eq("id", user.id).single();
  if (!profile?.organization_id) return NextResponse.json({ error: "No organization" }, { status: 400 });

  const { prospect_ids } = await request.json();
  const serviceClient = createServiceRoleClient();

  // Fetch prospects to score
  let query = serviceClient.from("prospects").select("id, owner_first_name, owner_last_name, property_address, estimated_value, equity_percent, ownership_years, source, motivation_signals").eq("organization_id", profile.organization_id);

  if (prospect_ids && Array.isArray(prospect_ids) && prospect_ids.length > 0) {
    query = query.in("id", prospect_ids);
  } else {
    query = query.eq("prospect_score", 0).limit(50); // Only score unscored prospects
  }

  const { data: prospects } = await query;
  if (!prospects || prospects.length === 0) {
    return NextResponse.json({ scored: 0, message: "No prospects to score" });
  }

  const scored = await scoreProspects(prospects);

  // Update scores in database
  for (const s of scored) {
    await serviceClient.from("prospects").update({
      prospect_score: s.score,
      ai_summary: s.summary,
      stage: s.score < 20 ? "archived" : s.score >= 50 ? "outreach" : "new",
    } as any).eq("id", s.id);
  }

  return NextResponse.json({ scored: scored.length, message: `Scored ${scored.length} prospects` });
}
```

- [ ] **Step 2: Create the draft outreach API**

Create `roi-plus/app/api/prospects/outreach/draft/route.ts`:

```typescript
import { NextResponse } from "next/server";
import { createServerSupabaseClient, createServiceRoleClient } from "@/lib/supabase/server";
import { draftOutreachMessage } from "@/lib/prospects/outreach";

export async function POST(request: Request) {
  const supabase = await createServerSupabaseClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const { data: profile } = await supabase.from("users").select("organization_id, full_name").eq("id", user.id).single();
  if (!profile?.organization_id) return NextResponse.json({ error: "No organization" }, { status: 400 });

  const { prospect_ids } = await request.json();
  const serviceClient = createServiceRoleClient();

  let query = serviceClient.from("prospects").select("*").eq("organization_id", profile.organization_id).eq("stage", "outreach").is("drafted_message", null);

  if (prospect_ids && Array.isArray(prospect_ids)) {
    query = query.in("id", prospect_ids);
  }

  const { data: prospects } = await query.limit(20);
  if (!prospects || prospects.length === 0) {
    return NextResponse.json({ drafted: 0, message: "No prospects ready for drafting" });
  }

  let drafted = 0;
  for (const prospect of prospects) {
    const message = await draftOutreachMessage(prospect, profile.full_name ?? "Your agent");

    await serviceClient.from("prospects").update({
      drafted_message: message,
      outreach_status: "drafted",
    } as any).eq("id", prospect.id);

    await serviceClient.from("prospect_outreach").insert({
      prospect_id: prospect.id,
      direction: "outbound",
      channel: "text",
      content: message,
      status: "drafted",
    } as any);

    drafted++;
  }

  return NextResponse.json({ drafted, message: `Drafted ${drafted} outreach messages` });
}
```

- [ ] **Step 3: Create the send outreach API**

Create `roi-plus/app/api/prospects/outreach/send/route.ts`:

```typescript
import { NextResponse } from "next/server";
import { createServerSupabaseClient, createServiceRoleClient } from "@/lib/supabase/server";
import { sendProspectOutreach } from "@/lib/prospects/outreach";

export async function POST(request: Request) {
  const supabase = await createServerSupabaseClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const { data: profile } = await supabase.from("users").select("organization_id").eq("id", user.id).single();
  if (!profile?.organization_id) return NextResponse.json({ error: "No organization" }, { status: 400 });

  const { prospect_id } = await request.json();
  const serviceClient = createServiceRoleClient();

  // Get prospect
  const { data: prospect } = await serviceClient.from("prospects").select("*").eq("id", prospect_id).single();
  if (!prospect) return NextResponse.json({ error: "Prospect not found" }, { status: 404 });
  if (!prospect.owner_phone) return NextResponse.json({ error: "Prospect has no phone number" }, { status: 400 });
  if (!prospect.drafted_message) return NextResponse.json({ error: "No drafted message" }, { status: 400 });

  // Send via Twilio
  const result = await sendProspectOutreach(profile.organization_id, prospect.owner_phone, prospect.drafted_message);

  if (result.success) {
    // Update prospect
    await serviceClient.from("prospects").update({
      outreach_status: "sent",
      outreach_count: (prospect.outreach_count ?? 0) + 1,
      last_outreach_at: new Date().toISOString(),
    } as any).eq("id", prospect_id);

    // Update outreach log
    await serviceClient.from("prospect_outreach").update({
      status: "sent",
      sent_at: new Date().toISOString(),
    } as any).eq("prospect_id", prospect_id).eq("status", "drafted").order("created_at", { ascending: false }).limit(1);

    return NextResponse.json({ success: true, message: `Message sent to ${prospect.owner_first_name}` });
  }

  // Twilio not connected — create task fallback
  if (result.message.includes("not connected")) {
    await serviceClient.from("tasks").insert({
      organization_id: profile.organization_id,
      user_id: user.id,
      title: `Text ${prospect.owner_first_name}: ${prospect.drafted_message?.substring(0, 50)}...`,
      description: `To: ${prospect.owner_phone}\nMessage: ${prospect.drafted_message}`,
      source: "jarvis",
    } as any);

    return NextResponse.json({ success: true, message: "Twilio not connected. Added to tasks instead." });
  }

  return NextResponse.json({ success: false, message: result.message }, { status: 400 });
}
```

- [ ] **Step 4: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 5: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/app/api/prospects/
git commit -m "feat: add prospect API routes — scoring, outreach drafting, and sending"
```

---

### Task 8: Push + Deploy + Migration + Test

- [ ] **Step 1: Push**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones && git push
```

- [ ] **Step 2: User runs migration SQL**

The user must paste `roi-plus/supabase/migrations/00003_prospects.sql` into the Supabase SQL Editor and run it. This creates the `prospects` and `prospect_outreach` tables with RLS.

- [ ] **Step 3: Test**

1. Sign in → click Prospects in sidebar (should now be enabled)
2. Should show empty state
3. Go to Prospects → Find → add a manual prospect (expired listing, owner name, address)
4. Prospect appears in list with score badge
5. Click the prospect → detail page shows property data
6. Test Jarvis: "How many prospects do I have?"
7. Test CSV import of prospects if available

- [ ] **Step 4: Fix issues and push**

```bash
git add roi-plus/ && git commit -m "fix: address prospecting engine testing issues" && git push
```
