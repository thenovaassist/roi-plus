# ROI+ Phase 2: Deal Management — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the full Deal Management module — deal CRUD, milestone timeline with calendar sync, stakeholder management, activity feed, contract parsing via Claude API, health score engine, and public client portal.

**Architecture:** Extends the Phase 1 Next.js 16 + Supabase + shadcn monolith. Server Actions for mutations, TanStack Query for reads, Zod for validation. Supabase Edge Function for contract parsing. All data flows through existing RLS policies.

**Tech Stack:** Next.js 16.2.3 (App Router), React 19, TypeScript, Tailwind v4, shadcn/ui (base-nova), @supabase/ssr, @tanstack/react-query 5, Zod 4, Anthropic SDK (Claude API for contract parsing), Lucide icons

**Builds on:** Phase 1 foundation at `roi-plus/`. Database tables already exist (deals, deal_milestones, deal_stakeholders, activities). RLS policies active. Auth working.

---

## File Structure (Phase 2 additions)

```
roi-plus/
├── app/
│   ├── (dashboard)/
│   │   └── deals/
│   │       ├── page.tsx                    # Deal list view (replaces placeholder)
│   │       ├── new/page.tsx                # New deal form
│   │       └── [id]/
│   │           ├── page.tsx                # Deal detail view
│   │           └── edit/page.tsx           # Edit deal form
│   ├── portal/
│   │   └── [slug]/page.tsx                 # Public client portal
│   └── api/
│       ├── deals/
│       │   ├── route.ts                    # GET list, POST create
│       │   ├── [id]/route.ts               # GET one, PATCH update, DELETE
│       │   └── [id]/parse-contract/route.ts # POST upload PDF → Claude parse
│       └── deals/[id]/milestones/
│           ├── route.ts                    # GET list, POST create
│           ├── [milestoneId]/route.ts      # PATCH update, DELETE
│           └── [milestoneId]/calendar/route.ts # GET .ics download
├── components/
│   └── modules/
│       └── deals/
│           ├── deal-list.tsx               # Table component for deal list
│           ├── deal-list-columns.tsx        # Column definitions for the table
│           ├── deal-list-toolbar.tsx        # Filters + "Add Deal" button
│           ├── deal-detail-header.tsx       # Property address, health, days remaining
│           ├── deal-timeline.tsx            # Vertical milestone tracker
│           ├── milestone-item.tsx           # Single milestone row with actions
│           ├── milestone-form.tsx           # Add/edit milestone modal
│           ├── stakeholder-panel.tsx        # Collapsible stakeholders list
│           ├── stakeholder-form.tsx         # Add/edit stakeholder modal
│           ├── activity-feed.tsx            # Chronological activity stream
│           ├── activity-entry.tsx           # Single activity row
│           ├── add-note-form.tsx            # Inline note input
│           ├── deal-form.tsx               # Create/edit deal form
│           ├── contract-upload.tsx          # PDF upload + parse UI
│           ├── contract-review.tsx          # Review parsed data before saving
│           ├── deal-health-badge.tsx        # Color-coded health score display
│           └── client-portal-view.tsx       # Public portal content
├── lib/
│   ├── deals/
│   │   ├── queries.ts                     # Supabase query functions
│   │   ├── actions.ts                     # Server-side mutation functions
│   │   ├── schemas.ts                     # Zod validation schemas
│   │   ├── milestones.ts                  # Milestone template definitions
│   │   └── health.ts                      # Health score calculation logic
│   ├── calendar/
│   │   └── ics.ts                         # .ics file generation
│   └── jarvis/
│       └── contract-parser.ts             # Claude API contract parsing logic
├── hooks/
│   ├── use-deals.ts                       # TanStack Query hooks for deals
│   ├── use-deal.ts                        # Single deal + milestones + stakeholders
│   └── use-activities.ts                  # Activities for a deal or contact
└── types/
    └── database.ts                        # Extended with all Phase 2 table types
```

---

### Task 1: Extend Database Types

**Files:**
- Modify: `roi-plus/types/database.ts`

- [ ] **Step 1: Read the current database.ts**

Read `roi-plus/types/database.ts` to see existing users and organizations types.

- [ ] **Step 2: Extend with all Phase 2 tables**

Add these table type definitions inside `Database.public.Tables`, after the existing `organizations` entry. Every type must match the SQL migration schema exactly (column names, types, nullability).

Add types for: `contacts`, `deals`, `deal_milestones`, `deal_stakeholders`, `activities`, `tasks`, `jarvis_insights`, `workflows`, `workflow_runs`, `message_queue`, `integrations`, `sync_log`, `emails`.

Column types mapping:
- `uuid` → `string`
- `text` → `string`
- `text NOT NULL` → `string` (Row), `string` (Insert required)
- `text` (nullable) → `string | null`
- `int` → `number`
- `numeric(x,y)` → `number`
- `boolean` → `boolean`
- `date` → `string` (ISO date)
- `timestamptz` → `string` (ISO timestamp)
- `jsonb` → `Json`
- `text[]` → `string[]`
- Columns with defaults → optional in `Insert` type
- `id uuid primary key default` → `id?: string` in Insert
- `created_at/updated_at` with defaults → optional in Insert

For `deals` Row type specifically:

```typescript
deals: {
  Row: {
    id: string;
    organization_id: string;
    agent_id: string;
    type: "buyer" | "seller" | "dual";
    status: "active" | "pending" | "closed" | "fallen_through" | "archived";
    property_address: string;
    city: string | null;
    state: string | null;
    zip: string | null;
    contract_price: number | null;
    earnest_money: number | null;
    option_fee: number | null;
    contract_date: string | null;
    projected_close_date: string | null;
    actual_close_date: string | null;
    health_score: number;
    client_contact_id: string | null;
    client_portal_slug: string | null;
    parsed_contract_data: Json | null;
    created_at: string;
    updated_at: string;
  };
  Insert: {
    id?: string;
    organization_id: string;
    agent_id: string;
    type?: "buyer" | "seller" | "dual";
    status?: "active" | "pending" | "closed" | "fallen_through" | "archived";
    property_address: string;
    city?: string | null;
    state?: string | null;
    zip?: string | null;
    contract_price?: number | null;
    earnest_money?: number | null;
    option_fee?: number | null;
    contract_date?: string | null;
    projected_close_date?: string | null;
    actual_close_date?: string | null;
    health_score?: number;
    client_contact_id?: string | null;
    client_portal_slug?: string | null;
    parsed_contract_data?: Json | null;
    created_at?: string;
    updated_at?: string;
  };
  Update: {
    organization_id?: string;
    agent_id?: string;
    type?: "buyer" | "seller" | "dual";
    status?: "active" | "pending" | "closed" | "fallen_through" | "archived";
    property_address?: string;
    city?: string | null;
    state?: string | null;
    zip?: string | null;
    contract_price?: number | null;
    earnest_money?: number | null;
    option_fee?: number | null;
    contract_date?: string | null;
    projected_close_date?: string | null;
    actual_close_date?: string | null;
    health_score?: number;
    client_contact_id?: string | null;
    client_portal_slug?: string | null;
    parsed_contract_data?: Json | null;
    updated_at?: string;
  };
};
```

Follow this same pattern for ALL tables listed in the migration. For `deal_milestones`:

```typescript
deal_milestones: {
  Row: {
    id: string;
    deal_id: string;
    name: string;
    label: string;
    milestone_date: string | null;
    completed_at: string | null;
    status: "upcoming" | "complete" | "overdue" | "at_risk";
    calendar_synced: boolean;
    calendar_event_id: string | null;
    reminder_config: Json | null;
    notes: string | null;
    is_custom: boolean;
    sort_order: number;
    created_at: string;
    updated_at: string;
  };
  Insert: {
    id?: string;
    deal_id: string;
    name: string;
    label: string;
    milestone_date?: string | null;
    completed_at?: string | null;
    status?: "upcoming" | "complete" | "overdue" | "at_risk";
    calendar_synced?: boolean;
    calendar_event_id?: string | null;
    reminder_config?: Json | null;
    notes?: string | null;
    is_custom?: boolean;
    sort_order?: number;
    created_at?: string;
    updated_at?: string;
  };
  Update: {
    deal_id?: string;
    name?: string;
    label?: string;
    milestone_date?: string | null;
    completed_at?: string | null;
    status?: "upcoming" | "complete" | "overdue" | "at_risk";
    calendar_synced?: boolean;
    calendar_event_id?: string | null;
    reminder_config?: Json | null;
    notes?: string | null;
    is_custom?: boolean;
    sort_order?: number;
    updated_at?: string;
  };
};
```

Do the same for: `deal_stakeholders`, `activities`, `contacts`, `tasks`. Skip the tables not needed for Phase 2 (jarvis_insights, workflows, workflow_runs, message_queue, integrations, sync_log, emails) — add them as empty stubs:

```typescript
// Phase 3+ tables — add full types when implementing
jarvis_insights: { Row: Record<string, unknown>; Insert: Record<string, unknown>; Update: Record<string, unknown> };
```

- [ ] **Step 3: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 4: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/types/
git commit -m "feat: extend database types with deals, milestones, stakeholders, activities, contacts, tasks"
```

---

### Task 2: Zod Validation Schemas + Milestone Templates

**Files:**
- Create: `roi-plus/lib/deals/schemas.ts`
- Create: `roi-plus/lib/deals/milestones.ts`

- [ ] **Step 1: Create Zod schemas**

Create `roi-plus/lib/deals/schemas.ts`:

```typescript
import { z } from "zod";

export const dealTypeEnum = z.enum(["buyer", "seller", "dual"]);
export const dealStatusEnum = z.enum(["active", "pending", "closed", "fallen_through", "archived"]);

export const createDealSchema = z.object({
  type: dealTypeEnum,
  property_address: z.string().min(1, "Property address is required"),
  city: z.string().optional(),
  state: z.string().optional(),
  zip: z.string().optional(),
  contract_price: z.coerce.number().positive().optional(),
  earnest_money: z.coerce.number().nonnegative().optional(),
  option_fee: z.coerce.number().nonnegative().optional(),
  contract_date: z.string().optional(),
  projected_close_date: z.string().optional(),
  client_contact_id: z.string().uuid().optional(),
});

export const updateDealSchema = createDealSchema.partial().extend({
  status: dealStatusEnum.optional(),
});

export type CreateDealInput = z.infer<typeof createDealSchema>;
export type UpdateDealInput = z.infer<typeof updateDealSchema>;

export const milestoneStatusEnum = z.enum(["upcoming", "complete", "overdue", "at_risk"]);

export const createMilestoneSchema = z.object({
  name: z.string().min(1, "Milestone name is required"),
  label: z.string().min(1, "Label is required"),
  milestone_date: z.string().optional(),
  notes: z.string().optional(),
  is_custom: z.boolean().default(true),
  sort_order: z.number().int().default(0),
});

export const updateMilestoneSchema = z.object({
  milestone_date: z.string().optional(),
  status: milestoneStatusEnum.optional(),
  completed_at: z.string().nullable().optional(),
  notes: z.string().nullable().optional(),
  calendar_synced: z.boolean().optional(),
  sort_order: z.number().int().optional(),
});

export type CreateMilestoneInput = z.infer<typeof createMilestoneSchema>;
export type UpdateMilestoneInput = z.infer<typeof updateMilestoneSchema>;

export const stakeholderRoleEnum = z.enum([
  "buyer", "seller", "buyer_agent", "seller_agent",
  "lender", "title", "inspector", "appraiser", "attorney", "other",
]);

export const createStakeholderSchema = z.object({
  role: stakeholderRoleEnum,
  name: z.string().min(1, "Name is required"),
  email: z.string().email().optional().or(z.literal("")),
  phone: z.string().optional(),
  company: z.string().optional(),
});

export type CreateStakeholderInput = z.infer<typeof createStakeholderSchema>;

export const addNoteSchema = z.object({
  content: z.string().min(1, "Note cannot be empty"),
});

export type AddNoteInput = z.infer<typeof addNoteSchema>;
```

- [ ] **Step 2: Create milestone templates**

Create `roi-plus/lib/deals/milestones.ts`:

```typescript
export interface MilestoneTemplate {
  name: string;
  label: string;
  sort_order: number;
}

export const buyerMilestones: MilestoneTemplate[] = [
  { name: "contract_executed", label: "Contract Executed", sort_order: 1 },
  { name: "earnest_money_due", label: "Earnest Money Due", sort_order: 2 },
  { name: "option_period_end", label: "Option Period End", sort_order: 3 },
  { name: "inspection_complete", label: "Inspection Complete", sort_order: 4 },
  { name: "appraisal_ordered", label: "Appraisal Ordered", sort_order: 5 },
  { name: "appraisal_due", label: "Appraisal Due", sort_order: 6 },
  { name: "financing_deadline", label: "Financing Approval Deadline", sort_order: 7 },
  { name: "title_commitment", label: "Title Commitment Due", sort_order: 8 },
  { name: "survey_due", label: "Survey Due", sort_order: 9 },
  { name: "final_walkthrough", label: "Final Walkthrough", sort_order: 10 },
  { name: "clear_to_close", label: "Clear to Close", sort_order: 11 },
  { name: "projected_close", label: "Projected Close Date", sort_order: 12 },
];

export const sellerMilestones: MilestoneTemplate[] = [
  { name: "contract_executed", label: "Contract Executed", sort_order: 1 },
  { name: "earnest_money_received", label: "Earnest Money Received", sort_order: 2 },
  { name: "option_period_end", label: "Option Period End", sort_order: 3 },
  { name: "inspection_repairs", label: "Inspection — Repair Negotiations", sort_order: 4 },
  { name: "appraisal", label: "Appraisal", sort_order: 5 },
  { name: "buyer_financing", label: "Buyer Financing Status", sort_order: 6 },
  { name: "title_clear", label: "Title Clear", sort_order: 7 },
  { name: "final_walkthrough", label: "Final Walkthrough", sort_order: 8 },
  { name: "projected_close", label: "Projected Close Date", sort_order: 9 },
];

export function getMilestoneTemplates(dealType: "buyer" | "seller" | "dual"): MilestoneTemplate[] {
  switch (dealType) {
    case "buyer":
      return buyerMilestones;
    case "seller":
      return sellerMilestones;
    case "dual":
      // Dual uses buyer milestones (superset) with seller-specific ones merged
      return buyerMilestones;
    default:
      return buyerMilestones;
  }
}
```

- [ ] **Step 3: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 4: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/lib/deals/
git commit -m "feat: add Zod validation schemas and milestone templates for deals"
```

---

### Task 3: Data Layer — Queries + Mutations + Hooks

**Files:**
- Create: `roi-plus/lib/deals/queries.ts`
- Create: `roi-plus/lib/deals/actions.ts`
- Create: `roi-plus/hooks/use-deals.ts`
- Create: `roi-plus/hooks/use-deal.ts`
- Create: `roi-plus/hooks/use-activities.ts`

- [ ] **Step 1: Create query functions**

Create `roi-plus/lib/deals/queries.ts`:

```typescript
import { createClient } from "@/lib/supabase/client";

export async function fetchDeals(status?: string) {
  const supabase = createClient();

  let query = supabase
    .from("deals")
    .select("*, client:contacts(first_name, last_name)")
    .order("health_score", { ascending: true });

  if (status && status !== "all") {
    query = query.eq("status", status);
  }

  const { data, error } = await query;
  if (error) throw error;
  return data;
}

export async function fetchDeal(id: string) {
  const supabase = createClient();

  const { data, error } = await supabase
    .from("deals")
    .select("*, client:contacts(first_name, last_name, email, phone)")
    .eq("id", id)
    .single();

  if (error) throw error;
  return data;
}

export async function fetchMilestones(dealId: string) {
  const supabase = createClient();

  const { data, error } = await supabase
    .from("deal_milestones")
    .select("*")
    .eq("deal_id", dealId)
    .order("sort_order", { ascending: true });

  if (error) throw error;
  return data;
}

export async function fetchStakeholders(dealId: string) {
  const supabase = createClient();

  const { data, error } = await supabase
    .from("deal_stakeholders")
    .select("*")
    .eq("deal_id", dealId)
    .order("created_at", { ascending: true });

  if (error) throw error;
  return data;
}

export async function fetchActivities(entityType: string, entityId: string) {
  const supabase = createClient();

  const { data, error } = await supabase
    .from("activities")
    .select("*")
    .eq("entity_type", entityType)
    .eq("entity_id", entityId)
    .order("created_at", { ascending: false })
    .limit(50);

  if (error) throw error;
  return data;
}

export async function fetchDealForPortal(slug: string) {
  const supabase = createClient();

  const { data, error } = await supabase
    .from("deals")
    .select(`
      property_address, city, state, zip, type, status,
      projected_close_date, agent:users(full_name, email, phone),
      milestones:deal_milestones(label, milestone_date, status, sort_order)
    `)
    .eq("client_portal_slug", slug)
    .single();

  if (error) throw error;
  return data;
}
```

- [ ] **Step 2: Create mutation functions**

Create `roi-plus/lib/deals/actions.ts`:

```typescript
import { createClient } from "@/lib/supabase/client";
import { getMilestoneTemplates } from "@/lib/deals/milestones";
import type { CreateDealInput, UpdateDealInput, CreateMilestoneInput, UpdateMilestoneInput, CreateStakeholderInput } from "@/lib/deals/schemas";

function generateSlug(): string {
  return Math.random().toString(36).substring(2, 10) + Date.now().toString(36);
}

export async function createDeal(input: CreateDealInput, agentId: string, organizationId: string) {
  const supabase = createClient();

  // Create the deal
  const { data: deal, error: dealError } = await supabase
    .from("deals")
    .insert({
      ...input,
      agent_id: agentId,
      organization_id: organizationId,
      client_portal_slug: generateSlug(),
    })
    .select()
    .single();

  if (dealError) throw dealError;

  // Auto-create milestones from template
  const templates = getMilestoneTemplates(input.type);
  const milestones = templates.map((t) => ({
    deal_id: deal.id,
    name: t.name,
    label: t.label,
    sort_order: t.sort_order,
    is_custom: false,
  }));

  if (milestones.length > 0) {
    const { error: milestoneError } = await supabase
      .from("deal_milestones")
      .insert(milestones);

    if (milestoneError) throw milestoneError;
  }

  // Log activity
  await supabase.from("activities").insert({
    organization_id: organizationId,
    entity_type: "deal",
    entity_id: deal.id,
    activity_type: "status_change",
    content: `Deal created for ${input.property_address}`,
    author_type: "system",
  });

  return deal;
}

export async function updateDeal(id: string, input: UpdateDealInput) {
  const supabase = createClient();

  const { data, error } = await supabase
    .from("deals")
    .update(input)
    .eq("id", id)
    .select()
    .single();

  if (error) throw error;
  return data;
}

export async function deleteDeal(id: string) {
  const supabase = createClient();

  const { error } = await supabase.from("deals").delete().eq("id", id);
  if (error) throw error;
}

export async function createMilestone(dealId: string, input: CreateMilestoneInput) {
  const supabase = createClient();

  const { data, error } = await supabase
    .from("deal_milestones")
    .insert({ deal_id: dealId, ...input })
    .select()
    .single();

  if (error) throw error;
  return data;
}

export async function updateMilestone(id: string, input: UpdateMilestoneInput) {
  const supabase = createClient();

  const { data, error } = await supabase
    .from("deal_milestones")
    .update(input)
    .eq("id", id)
    .select()
    .single();

  if (error) throw error;
  return data;
}

export async function completeMilestone(id: string) {
  return updateMilestone(id, {
    status: "complete",
    completed_at: new Date().toISOString(),
  });
}

export async function deleteMilestone(id: string) {
  const supabase = createClient();

  const { error } = await supabase.from("deal_milestones").delete().eq("id", id);
  if (error) throw error;
}

export async function createStakeholder(dealId: string, input: CreateStakeholderInput) {
  const supabase = createClient();

  const { data, error } = await supabase
    .from("deal_stakeholders")
    .insert({ deal_id: dealId, ...input })
    .select()
    .single();

  if (error) throw error;
  return data;
}

export async function deleteStakeholder(id: string) {
  const supabase = createClient();

  const { error } = await supabase.from("deal_stakeholders").delete().eq("id", id);
  if (error) throw error;
}

export async function addActivityNote(
  organizationId: string,
  entityType: "deal" | "contact",
  entityId: string,
  content: string,
  authorId: string
) {
  const supabase = createClient();

  const { data, error } = await supabase
    .from("activities")
    .insert({
      organization_id: organizationId,
      entity_type: entityType,
      entity_id: entityId,
      activity_type: "note",
      content,
      author_type: "user",
      author_id: authorId,
    })
    .select()
    .single();

  if (error) throw error;
  return data;
}
```

- [ ] **Step 3: Create TanStack Query hooks**

Create `roi-plus/hooks/use-deals.ts`:

```typescript
"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchDeals } from "@/lib/deals/queries";
import { createDeal, updateDeal, deleteDeal } from "@/lib/deals/actions";
import { useAuth } from "@/components/providers/auth-provider";
import { useUser } from "@/hooks/use-user";
import { toast } from "sonner";
import type { CreateDealInput, UpdateDealInput } from "@/lib/deals/schemas";

export function useDeals(status?: string) {
  return useQuery({
    queryKey: ["deals", status ?? "all"],
    queryFn: () => fetchDeals(status),
  });
}

export function useCreateDeal() {
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const { data: profile } = useUser();

  return useMutation({
    mutationFn: (input: CreateDealInput) => {
      if (!user?.id || !profile?.organization_id) {
        throw new Error("User not authenticated");
      }
      return createDeal(input, user.id, profile.organization_id);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["deals"] });
      toast.success("Deal created");
    },
    onError: (error: Error) => {
      toast.error(error.message);
    },
  });
}

export function useUpdateDeal() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ id, input }: { id: string; input: UpdateDealInput }) =>
      updateDeal(id, input),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["deals"] });
      queryClient.invalidateQueries({ queryKey: ["deal", data.id] });
      toast.success("Deal updated");
    },
    onError: (error: Error) => {
      toast.error(error.message);
    },
  });
}

export function useDeleteDeal() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => deleteDeal(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["deals"] });
      toast.success("Deal deleted");
    },
    onError: (error: Error) => {
      toast.error(error.message);
    },
  });
}
```

Create `roi-plus/hooks/use-deal.ts`:

```typescript
"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchDeal, fetchMilestones, fetchStakeholders } from "@/lib/deals/queries";
import {
  createMilestone, updateMilestone, completeMilestone, deleteMilestone,
  createStakeholder, deleteStakeholder,
} from "@/lib/deals/actions";
import { toast } from "sonner";
import type { CreateMilestoneInput, UpdateMilestoneInput, CreateStakeholderInput } from "@/lib/deals/schemas";

export function useDeal(id: string) {
  return useQuery({
    queryKey: ["deal", id],
    queryFn: () => fetchDeal(id),
    enabled: !!id,
  });
}

export function useMilestones(dealId: string) {
  return useQuery({
    queryKey: ["milestones", dealId],
    queryFn: () => fetchMilestones(dealId),
    enabled: !!dealId,
  });
}

export function useStakeholders(dealId: string) {
  return useQuery({
    queryKey: ["stakeholders", dealId],
    queryFn: () => fetchStakeholders(dealId),
    enabled: !!dealId,
  });
}

export function useCreateMilestone(dealId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (input: CreateMilestoneInput) => createMilestone(dealId, input),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["milestones", dealId] });
      toast.success("Milestone added");
    },
    onError: (error: Error) => toast.error(error.message),
  });
}

export function useUpdateMilestone(dealId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ id, input }: { id: string; input: UpdateMilestoneInput }) =>
      updateMilestone(id, input),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["milestones", dealId] });
      queryClient.invalidateQueries({ queryKey: ["deal", dealId] });
    },
    onError: (error: Error) => toast.error(error.message),
  });
}

export function useCompleteMilestone(dealId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => completeMilestone(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["milestones", dealId] });
      toast.success("Milestone completed");
    },
    onError: (error: Error) => toast.error(error.message),
  });
}

export function useDeleteMilestone(dealId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => deleteMilestone(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["milestones", dealId] });
      toast.success("Milestone removed");
    },
    onError: (error: Error) => toast.error(error.message),
  });
}

export function useCreateStakeholder(dealId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (input: CreateStakeholderInput) => createStakeholder(dealId, input),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["stakeholders", dealId] });
      toast.success("Stakeholder added");
    },
    onError: (error: Error) => toast.error(error.message),
  });
}

export function useDeleteStakeholder(dealId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => deleteStakeholder(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["stakeholders", dealId] });
      toast.success("Stakeholder removed");
    },
    onError: (error: Error) => toast.error(error.message),
  });
}
```

Create `roi-plus/hooks/use-activities.ts`:

```typescript
"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchActivities } from "@/lib/deals/queries";
import { addActivityNote } from "@/lib/deals/actions";
import { useAuth } from "@/components/providers/auth-provider";
import { useUser } from "@/hooks/use-user";
import { toast } from "sonner";

export function useActivities(entityType: string, entityId: string) {
  return useQuery({
    queryKey: ["activities", entityType, entityId],
    queryFn: () => fetchActivities(entityType, entityId),
    enabled: !!entityId,
  });
}

export function useAddNote(entityType: "deal" | "contact", entityId: string) {
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const { data: profile } = useUser();

  return useMutation({
    mutationFn: (content: string) => {
      if (!user?.id || !profile?.organization_id) {
        throw new Error("User not authenticated");
      }
      return addActivityNote(profile.organization_id, entityType, entityId, content, user.id);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["activities", entityType, entityId] });
      toast.success("Note added");
    },
    onError: (error: Error) => toast.error(error.message),
  });
}
```

- [ ] **Step 4: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 5: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/lib/deals/ roi-plus/hooks/
git commit -m "feat: add deal data layer — queries, mutations, and TanStack Query hooks"
```

---

### Task 4: Install Additional shadcn Components

**Files:** shadcn components added via CLI

- [ ] **Step 1: Install table and form components needed for deal UI**

```bash
cd roi-plus
npx shadcn@latest add table select textarea tabs popover calendar checkbox switch
```

These are needed for: deal list table, deal form selects, activity notes textarea, deal detail tabs, milestone date picker popover + calendar, stakeholder checkboxes, settings switches.

- [ ] **Step 2: Verify build**

```bash
npm run build
```

- [ ] **Step 3: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/
git commit -m "feat: install additional shadcn components for deal management UI"
```

---

### Task 5: Deal Form + Create Deal Page

**Files:**
- Create: `roi-plus/components/modules/deals/deal-form.tsx`
- Create: `roi-plus/app/(dashboard)/deals/new/page.tsx`

- [ ] **Step 1: Create the deal form component**

Create `roi-plus/components/modules/deals/deal-form.tsx`:

```typescript
"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useCreateDeal } from "@/hooks/use-deals";
import { createDealSchema, type CreateDealInput } from "@/lib/deals/schemas";
import { toast } from "sonner";

export function DealForm() {
  const router = useRouter();
  const createDeal = useCreateDeal();

  const [formData, setFormData] = useState<Partial<CreateDealInput>>({
    type: "buyer",
    property_address: "",
  });

  function updateField<K extends keyof CreateDealInput>(key: K, value: CreateDealInput[K]) {
    setFormData((prev) => ({ ...prev, [key]: value }));
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();

    const result = createDealSchema.safeParse(formData);
    if (!result.success) {
      const firstError = result.error.errors[0];
      toast.error(firstError?.message ?? "Invalid form data");
      return;
    }

    createDeal.mutate(result.data, {
      onSuccess: (deal) => {
        router.push(`/deals/${deal.id}`);
      },
    });
  }

  return (
    <form onSubmit={handleSubmit} className="mx-auto max-w-2xl space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>Deal Type</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex gap-2">
            {(["buyer", "seller", "dual"] as const).map((type) => (
              <Button
                key={type}
                type="button"
                variant={formData.type === type ? "default" : "outline"}
                onClick={() => updateField("type", type)}
                className="flex-1 capitalize"
              >
                {type}
              </Button>
            ))}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Property</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="address">Property Address *</Label>
            <Input
              id="address"
              placeholder="123 Main St"
              value={formData.property_address ?? ""}
              onChange={(e) => updateField("property_address", e.target.value)}
              required
            />
          </div>
          <div className="grid grid-cols-3 gap-4">
            <div className="space-y-2">
              <Label htmlFor="city">City</Label>
              <Input
                id="city"
                placeholder="El Paso"
                value={formData.city ?? ""}
                onChange={(e) => updateField("city", e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="state">State</Label>
              <Input
                id="state"
                placeholder="TX"
                value={formData.state ?? ""}
                onChange={(e) => updateField("state", e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="zip">ZIP</Label>
              <Input
                id="zip"
                placeholder="79901"
                value={formData.zip ?? ""}
                onChange={(e) => updateField("zip", e.target.value)}
              />
            </div>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Financials</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-3 gap-4">
            <div className="space-y-2">
              <Label htmlFor="price">Contract Price</Label>
              <Input
                id="price"
                type="number"
                placeholder="350000"
                value={formData.contract_price ?? ""}
                onChange={(e) => updateField("contract_price", e.target.value ? Number(e.target.value) : undefined)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="earnest">Earnest Money</Label>
              <Input
                id="earnest"
                type="number"
                placeholder="5000"
                value={formData.earnest_money ?? ""}
                onChange={(e) => updateField("earnest_money", e.target.value ? Number(e.target.value) : undefined)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="option">Option Fee</Label>
              <Input
                id="option"
                type="number"
                placeholder="500"
                value={formData.option_fee ?? ""}
                onChange={(e) => updateField("option_fee", e.target.value ? Number(e.target.value) : undefined)}
              />
            </div>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Key Dates</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-2">
              <Label htmlFor="contract-date">Contract Date</Label>
              <Input
                id="contract-date"
                type="date"
                value={formData.contract_date ?? ""}
                onChange={(e) => updateField("contract_date", e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="close-date">Projected Close Date</Label>
              <Input
                id="close-date"
                type="date"
                value={formData.projected_close_date ?? ""}
                onChange={(e) => updateField("projected_close_date", e.target.value)}
              />
            </div>
          </div>
        </CardContent>
      </Card>

      <div className="flex justify-end gap-3">
        <Button type="button" variant="outline" onClick={() => router.back()}>
          Cancel
        </Button>
        <Button type="submit" disabled={createDeal.isPending}>
          {createDeal.isPending ? "Creating..." : "Create Deal"}
        </Button>
      </div>
    </form>
  );
}
```

- [ ] **Step 2: Create the new deal page**

Create `roi-plus/app/(dashboard)/deals/new/page.tsx`:

```typescript
import { DealForm } from "@/components/modules/deals/deal-form";

export default function NewDealPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">New Deal</h1>
        <p className="text-sm text-muted-foreground">
          Create a new transaction to track.
        </p>
      </div>
      <DealForm />
    </div>
  );
}
```

- [ ] **Step 3: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 4: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/
git commit -m "feat: add deal creation form with type, property, financials, and dates"
```

---

### Task 6: Deal List View

**Files:**
- Create: `roi-plus/components/modules/deals/deal-health-badge.tsx`
- Create: `roi-plus/components/modules/deals/deal-list.tsx`
- Modify: `roi-plus/app/(dashboard)/deals/page.tsx` (replace placeholder)

- [ ] **Step 1: Create the health badge component**

Create `roi-plus/components/modules/deals/deal-health-badge.tsx`:

```typescript
import { cn } from "@/lib/utils";

interface DealHealthBadgeProps {
  score: number;
  size?: "sm" | "md";
}

export function DealHealthBadge({ score, size = "sm" }: DealHealthBadgeProps) {
  const color =
    score >= 70
      ? "bg-success/15 text-success"
      : score >= 40
        ? "bg-warning/15 text-warning"
        : "bg-destructive/15 text-destructive";

  return (
    <span
      className={cn(
        "inline-flex items-center justify-center rounded-full font-semibold",
        color,
        size === "sm" ? "h-7 w-7 text-xs" : "h-9 w-9 text-sm"
      )}
    >
      {score}
    </span>
  );
}
```

- [ ] **Step 2: Create the deal list component**

Create `roi-plus/components/modules/deals/deal-list.tsx`:

```typescript
"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useDeals } from "@/hooks/use-deals";
import { DealHealthBadge } from "@/components/modules/deals/deal-health-badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Plus, Handshake } from "lucide-react";
import { formatDistanceToNow } from "@/lib/deals/utils";

export function DealList() {
  const { data: deals, isLoading, error } = useDeals("all");
  const router = useRouter();

  if (isLoading) {
    return (
      <div className="space-y-3">
        {Array.from({ length: 5 }).map((_, i) => (
          <Skeleton key={i} className="h-16 w-full rounded-lg" />
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-lg border border-destructive/20 bg-destructive/5 p-4 text-sm text-destructive">
        Failed to load deals: {error.message}
      </div>
    );
  }

  if (!deals || deals.length === 0) {
    return (
      <div className="flex min-h-[400px] flex-col items-center justify-center rounded-lg border border-dashed">
        <Handshake className="mb-3 h-10 w-10 text-muted-foreground/30" />
        <p className="text-sm font-medium text-muted-foreground">No deals yet</p>
        <p className="mt-1 text-xs text-muted-foreground/60">
          Create your first deal to start tracking.
        </p>
        <Button className="mt-4" onClick={() => router.push("/deals/new")}>
          <Plus className="mr-2 h-4 w-4" />
          New Deal
        </Button>
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-lg border">
      <table className="w-full">
        <thead>
          <tr className="border-b bg-muted/30">
            <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-muted-foreground">Property</th>
            <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-muted-foreground">Client</th>
            <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-muted-foreground">Type</th>
            <th className="px-4 py-3 text-center text-xs font-medium uppercase tracking-wide text-muted-foreground">Health</th>
            <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-muted-foreground">Close Date</th>
            <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-muted-foreground">Status</th>
          </tr>
        </thead>
        <tbody>
          {deals.map((deal) => (
            <tr
              key={deal.id}
              className="cursor-pointer border-b transition-colors hover:bg-muted/20"
              onClick={() => router.push(`/deals/${deal.id}`)}
            >
              <td className="px-4 py-3">
                <div className="font-medium">{deal.property_address}</div>
                <div className="text-xs text-muted-foreground">
                  {[deal.city, deal.state, deal.zip].filter(Boolean).join(", ")}
                </div>
              </td>
              <td className="px-4 py-3 text-sm">
                {deal.client
                  ? `${deal.client.first_name} ${deal.client.last_name ?? ""}`.trim()
                  : "—"}
              </td>
              <td className="px-4 py-3">
                <span className="rounded-md bg-muted px-2 py-0.5 text-xs capitalize">
                  {deal.type}
                </span>
              </td>
              <td className="px-4 py-3 text-center">
                <DealHealthBadge score={deal.health_score} />
              </td>
              <td className="px-4 py-3 text-sm text-muted-foreground">
                {deal.projected_close_date ?? "—"}
              </td>
              <td className="px-4 py-3">
                <span className="rounded-md bg-muted px-2 py-0.5 text-xs capitalize">
                  {deal.status}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
```

- [ ] **Step 3: Create a date utility helper**

Create `roi-plus/lib/deals/utils.ts`:

```typescript
export function formatDistanceToNow(dateStr: string | null): string {
  if (!dateStr) return "—";

  const date = new Date(dateStr);
  const now = new Date();
  const diffMs = date.getTime() - now.getTime();
  const diffDays = Math.ceil(diffMs / (1000 * 60 * 60 * 24));

  if (diffDays < 0) return `${Math.abs(diffDays)}d overdue`;
  if (diffDays === 0) return "Today";
  if (diffDays === 1) return "Tomorrow";
  if (diffDays <= 30) return `${diffDays}d`;
  return `${Math.floor(diffDays / 30)}mo`;
}

export function formatCurrency(amount: number | null): string {
  if (amount == null) return "—";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(amount);
}
```

- [ ] **Step 4: Replace the deals page placeholder**

Replace `roi-plus/app/(dashboard)/deals/page.tsx` with:

```typescript
import Link from "next/link";
import { DealList } from "@/components/modules/deals/deal-list";
import { Button } from "@/components/ui/button";
import { Plus } from "lucide-react";

export default function DealsPage() {
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Deals</h1>
          <p className="text-sm text-muted-foreground">
            Track every transaction from contract to close.
          </p>
        </div>
        <Link href="/deals/new">
          <Button>
            <Plus className="mr-2 h-4 w-4" />
            New Deal
          </Button>
        </Link>
      </div>
      <DealList />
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
git add roi-plus/
git commit -m "feat: add deal list view with health badges, empty state, and table layout"
```

---

### Task 7: Deal Detail Page — Timeline + Milestones

**Files:**
- Create: `roi-plus/components/modules/deals/deal-detail-header.tsx`
- Create: `roi-plus/components/modules/deals/deal-timeline.tsx`
- Create: `roi-plus/components/modules/deals/milestone-item.tsx`
- Create: `roi-plus/components/modules/deals/milestone-form.tsx`
- Create: `roi-plus/app/(dashboard)/deals/[id]/page.tsx`

- [ ] **Step 1: Create the deal detail header**

Create `roi-plus/components/modules/deals/deal-detail-header.tsx`:

```typescript
"use client";

import { DealHealthBadge } from "@/components/modules/deals/deal-health-badge";
import { formatCurrency, formatDistanceToNow } from "@/lib/deals/utils";
import { Badge } from "@/components/ui/badge";
import type { Database } from "@/types/database";

type Deal = Database["public"]["Tables"]["deals"]["Row"];

interface DealDetailHeaderProps {
  deal: Deal & { client?: { first_name: string; last_name: string | null; email: string | null; phone: string | null } | null };
}

export function DealDetailHeader({ deal }: DealDetailHeaderProps) {
  return (
    <div className="flex items-start justify-between">
      <div className="space-y-1">
        <h1 className="text-2xl font-semibold tracking-tight">
          {deal.property_address}
        </h1>
        <div className="flex items-center gap-3 text-sm text-muted-foreground">
          {deal.city && <span>{deal.city}, {deal.state} {deal.zip}</span>}
          <Badge variant="outline" className="capitalize">{deal.type}</Badge>
          <Badge variant="outline" className="capitalize">{deal.status}</Badge>
          {deal.contract_price && (
            <span className="font-medium text-foreground">
              {formatCurrency(deal.contract_price)}
            </span>
          )}
        </div>
        {deal.client && (
          <p className="text-sm text-muted-foreground">
            Client: {deal.client.first_name} {deal.client.last_name ?? ""}
          </p>
        )}
      </div>
      <div className="flex items-center gap-4 text-right">
        <div>
          <div className="text-xs text-muted-foreground">Health</div>
          <DealHealthBadge score={deal.health_score} size="md" />
        </div>
        <div>
          <div className="text-xs text-muted-foreground">Close</div>
          <div className="text-lg font-semibold">
            {formatDistanceToNow(deal.projected_close_date)}
          </div>
        </div>
      </div>
    </div>
  );
}
```

- [ ] **Step 2: Create the milestone item component**

Create `roi-plus/components/modules/deals/milestone-item.tsx`:

```typescript
"use client";

import { Check, Circle, AlertTriangle, Clock, Calendar, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { useCompleteMilestone, useDeleteMilestone } from "@/hooks/use-deal";
import type { Database } from "@/types/database";

type Milestone = Database["public"]["Tables"]["deal_milestones"]["Row"];

interface MilestoneItemProps {
  milestone: Milestone;
  dealId: string;
}

const statusConfig = {
  complete: { icon: Check, color: "text-success", bg: "bg-success/15", line: "bg-success" },
  upcoming: { icon: Circle, color: "text-muted-foreground", bg: "bg-muted", line: "bg-border" },
  overdue: { icon: AlertTriangle, color: "text-destructive", bg: "bg-destructive/15", line: "bg-destructive" },
  at_risk: { icon: Clock, color: "text-warning", bg: "bg-warning/15", line: "bg-warning" },
};

export function MilestoneItem({ milestone, dealId }: MilestoneItemProps) {
  const completeMutation = useCompleteMilestone(dealId);
  const deleteMutation = useDeleteMilestone(dealId);
  const config = statusConfig[milestone.status];
  const Icon = config.icon;

  return (
    <div className="group flex items-start gap-3 py-3">
      {/* Status icon */}
      <div className={cn("flex h-7 w-7 shrink-0 items-center justify-center rounded-full", config.bg)}>
        <Icon className={cn("h-3.5 w-3.5", config.color)} />
      </div>

      {/* Content */}
      <div className="flex-1 min-w-0">
        <div className="flex items-center justify-between">
          <span className={cn(
            "text-sm font-medium",
            milestone.status === "complete" && "line-through text-muted-foreground"
          )}>
            {milestone.label}
          </span>
          <div className="flex items-center gap-1 opacity-0 transition-opacity group-hover:opacity-100">
            {milestone.status !== "complete" && (
              <Button
                variant="ghost"
                size="icon"
                className="h-6 w-6"
                onClick={() => completeMutation.mutate(milestone.id)}
                disabled={completeMutation.isPending}
              >
                <Check className="h-3 w-3" />
              </Button>
            )}
            {milestone.is_custom && (
              <Button
                variant="ghost"
                size="icon"
                className="h-6 w-6 text-destructive"
                onClick={() => deleteMutation.mutate(milestone.id)}
                disabled={deleteMutation.isPending}
              >
                <Trash2 className="h-3 w-3" />
              </Button>
            )}
          </div>
        </div>
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          {milestone.milestone_date && (
            <span className="flex items-center gap-1">
              <Calendar className="h-3 w-3" />
              {milestone.milestone_date}
            </span>
          )}
          {milestone.notes && <span>· {milestone.notes}</span>}
        </div>
      </div>
    </div>
  );
}
```

- [ ] **Step 3: Create the milestone form**

Create `roi-plus/components/modules/deals/milestone-form.tsx`:

```typescript
"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { useCreateMilestone } from "@/hooks/use-deal";
import { Plus } from "lucide-react";

interface MilestoneFormProps {
  dealId: string;
}

export function MilestoneForm({ dealId }: MilestoneFormProps) {
  const [open, setOpen] = useState(false);
  const [label, setLabel] = useState("");
  const [date, setDate] = useState("");
  const [notes, setNotes] = useState("");
  const createMilestone = useCreateMilestone(dealId);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!label.trim()) return;

    createMilestone.mutate(
      {
        name: label.toLowerCase().replace(/\s+/g, "_"),
        label: label.trim(),
        milestone_date: date || undefined,
        notes: notes || undefined,
        is_custom: true,
        sort_order: 99,
      },
      {
        onSuccess: () => {
          setOpen(false);
          setLabel("");
          setDate("");
          setNotes("");
        },
      }
    );
  }

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button variant="outline" size="sm" className="gap-1">
          <Plus className="h-3.5 w-3.5" />
          Add Milestone
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Add Custom Milestone</DialogTitle>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-2">
            <Label>Milestone Name *</Label>
            <Input
              placeholder="HOA Document Review"
              value={label}
              onChange={(e) => setLabel(e.target.value)}
              required
            />
          </div>
          <div className="space-y-2">
            <Label>Date</Label>
            <Input
              type="date"
              value={date}
              onChange={(e) => setDate(e.target.value)}
            />
          </div>
          <div className="space-y-2">
            <Label>Notes</Label>
            <Input
              placeholder="Optional notes..."
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={createMilestone.isPending}>
              {createMilestone.isPending ? "Adding..." : "Add Milestone"}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
```

- [ ] **Step 4: Create the deal timeline component**

Create `roi-plus/components/modules/deals/deal-timeline.tsx`:

```typescript
"use client";

import { useMilestones } from "@/hooks/use-deal";
import { MilestoneItem } from "@/components/modules/deals/milestone-item";
import { MilestoneForm } from "@/components/modules/deals/milestone-form";
import { Skeleton } from "@/components/ui/skeleton";

interface DealTimelineProps {
  dealId: string;
}

export function DealTimeline({ dealId }: DealTimelineProps) {
  const { data: milestones, isLoading } = useMilestones(dealId);

  if (isLoading) {
    return (
      <div className="space-y-3">
        {Array.from({ length: 6 }).map((_, i) => (
          <Skeleton key={i} className="h-12 w-full" />
        ))}
      </div>
    );
  }

  return (
    <div>
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
          Timeline
        </h2>
        <MilestoneForm dealId={dealId} />
      </div>
      <div className="divide-y">
        {milestones?.map((milestone) => (
          <MilestoneItem key={milestone.id} milestone={milestone} dealId={dealId} />
        ))}
        {(!milestones || milestones.length === 0) && (
          <p className="py-6 text-center text-sm text-muted-foreground">
            No milestones yet. Add one to start tracking.
          </p>
        )}
      </div>
    </div>
  );
}
```

- [ ] **Step 5: Create the deal detail page**

Create `roi-plus/app/(dashboard)/deals/[id]/page.tsx`:

```typescript
"use client";

import { use } from "react";
import { useRouter } from "next/navigation";
import { useDeal } from "@/hooks/use-deal";
import { DealDetailHeader } from "@/components/modules/deals/deal-detail-header";
import { DealTimeline } from "@/components/modules/deals/deal-timeline";
import { StakeholderPanel } from "@/components/modules/deals/stakeholder-panel";
import { ActivityFeed } from "@/components/modules/deals/activity-feed";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { ArrowLeft } from "lucide-react";

export default function DealDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const { data: deal, isLoading, error } = useDeal(id);
  const router = useRouter();

  if (isLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-20 w-full" />
        <div className="grid grid-cols-5 gap-6">
          <div className="col-span-3 space-y-3">
            {Array.from({ length: 8 }).map((_, i) => (
              <Skeleton key={i} className="h-12 w-full" />
            ))}
          </div>
          <div className="col-span-2 space-y-3">
            {Array.from({ length: 5 }).map((_, i) => (
              <Skeleton key={i} className="h-16 w-full" />
            ))}
          </div>
        </div>
      </div>
    );
  }

  if (error || !deal) {
    return (
      <div className="space-y-4">
        <Button variant="ghost" size="sm" onClick={() => router.push("/deals")}>
          <ArrowLeft className="mr-2 h-4 w-4" />
          Back to Deals
        </Button>
        <div className="rounded-lg border border-destructive/20 bg-destructive/5 p-4 text-sm text-destructive">
          {error?.message ?? "Deal not found"}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <Button variant="ghost" size="sm" onClick={() => router.push("/deals")}>
        <ArrowLeft className="mr-2 h-4 w-4" />
        Back to Deals
      </Button>

      <DealDetailHeader deal={deal} />

      <div className="grid grid-cols-5 gap-6">
        {/* Left: Timeline */}
        <div className="col-span-3 space-y-6">
          <DealTimeline dealId={id} />
        </div>

        {/* Right: Stakeholders + Activity */}
        <div className="col-span-2 space-y-6">
          <StakeholderPanel dealId={id} />
          <ActivityFeed entityType="deal" entityId={id} />
        </div>
      </div>
    </div>
  );
}
```

Note: This references `StakeholderPanel` and `ActivityFeed` which are built in the next two tasks. If the build fails due to missing imports, create empty stub files for now:
- `roi-plus/components/modules/deals/stakeholder-panel.tsx` exporting `function StakeholderPanel({ dealId }: { dealId: string }) { return null; }`
- `roi-plus/components/modules/deals/activity-feed.tsx` exporting `function ActivityFeed({ entityType, entityId }: { entityType: string; entityId: string }) { return null; }`

- [ ] **Step 6: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 7: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/
git commit -m "feat: add deal detail page with timeline, milestones, and header"
```

---

### Task 8: Stakeholder Panel + Activity Feed

**Files:**
- Create or replace: `roi-plus/components/modules/deals/stakeholder-panel.tsx`
- Create: `roi-plus/components/modules/deals/stakeholder-form.tsx`
- Create or replace: `roi-plus/components/modules/deals/activity-feed.tsx`
- Create: `roi-plus/components/modules/deals/activity-entry.tsx`
- Create: `roi-plus/components/modules/deals/add-note-form.tsx`

- [ ] **Step 1: Create the stakeholder form**

Create `roi-plus/components/modules/deals/stakeholder-form.tsx`:

```typescript
"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { useCreateStakeholder } from "@/hooks/use-deal";
import { stakeholderRoleEnum } from "@/lib/deals/schemas";
import { Plus } from "lucide-react";

interface StakeholderFormProps {
  dealId: string;
}

const roleLabels: Record<string, string> = {
  buyer: "Buyer",
  seller: "Seller",
  buyer_agent: "Buyer's Agent",
  seller_agent: "Seller's Agent",
  lender: "Lender",
  title: "Title Company",
  inspector: "Inspector",
  appraiser: "Appraiser",
  attorney: "Attorney",
  other: "Other",
};

export function StakeholderForm({ dealId }: StakeholderFormProps) {
  const [open, setOpen] = useState(false);
  const [role, setRole] = useState<string>("lender");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [company, setCompany] = useState("");
  const createStakeholder = useCreateStakeholder(dealId);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim()) return;

    const parsed = stakeholderRoleEnum.safeParse(role);
    if (!parsed.success) return;

    createStakeholder.mutate(
      { role: parsed.data, name: name.trim(), email: email || undefined, phone: phone || undefined, company: company || undefined },
      {
        onSuccess: () => {
          setOpen(false);
          setName("");
          setEmail("");
          setPhone("");
          setCompany("");
        },
      }
    );
  }

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button variant="outline" size="sm" className="gap-1">
          <Plus className="h-3.5 w-3.5" />
          Add
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Add Stakeholder</DialogTitle>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-2">
            <Label>Role *</Label>
            <select
              value={role}
              onChange={(e) => setRole(e.target.value)}
              className="w-full rounded-md border bg-background px-3 py-2 text-sm"
            >
              {Object.entries(roleLabels).map(([value, label]) => (
                <option key={value} value={value}>{label}</option>
              ))}
            </select>
          </div>
          <div className="space-y-2">
            <Label>Name *</Label>
            <Input placeholder="John Smith" value={name} onChange={(e) => setName(e.target.value)} required />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-2">
              <Label>Email</Label>
              <Input type="email" placeholder="john@example.com" value={email} onChange={(e) => setEmail(e.target.value)} />
            </div>
            <div className="space-y-2">
              <Label>Phone</Label>
              <Input placeholder="(915) 555-0123" value={phone} onChange={(e) => setPhone(e.target.value)} />
            </div>
          </div>
          <div className="space-y-2">
            <Label>Company</Label>
            <Input placeholder="ABC Lending" value={company} onChange={(e) => setCompany(e.target.value)} />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit" disabled={createStakeholder.isPending}>
              {createStakeholder.isPending ? "Adding..." : "Add Stakeholder"}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
```

- [ ] **Step 2: Create the stakeholder panel**

Create `roi-plus/components/modules/deals/stakeholder-panel.tsx`:

```typescript
"use client";

import { useStakeholders, useDeleteStakeholder } from "@/hooks/use-deal";
import { StakeholderForm } from "@/components/modules/deals/stakeholder-form";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Trash2, Mail, Phone } from "lucide-react";

const roleLabels: Record<string, string> = {
  buyer: "Buyer", seller: "Seller", buyer_agent: "Buyer's Agent",
  seller_agent: "Seller's Agent", lender: "Lender", title: "Title",
  inspector: "Inspector", appraiser: "Appraiser", attorney: "Attorney", other: "Other",
};

interface StakeholderPanelProps {
  dealId: string;
}

export function StakeholderPanel({ dealId }: StakeholderPanelProps) {
  const { data: stakeholders, isLoading } = useStakeholders(dealId);
  const deleteMutation = useDeleteStakeholder(dealId);

  return (
    <div>
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
          Stakeholders
        </h2>
        <StakeholderForm dealId={dealId} />
      </div>

      {isLoading ? (
        <div className="space-y-2">
          {Array.from({ length: 3 }).map((_, i) => (
            <Skeleton key={i} className="h-14 w-full" />
          ))}
        </div>
      ) : !stakeholders || stakeholders.length === 0 ? (
        <p className="py-4 text-center text-xs text-muted-foreground">
          No stakeholders added yet.
        </p>
      ) : (
        <div className="space-y-2">
          {stakeholders.map((s) => (
            <div key={s.id} className="group flex items-center gap-3 rounded-lg border p-3">
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2">
                  <span className="text-sm font-medium">{s.name}</span>
                  <span className="rounded bg-muted px-1.5 py-0.5 text-[10px] text-muted-foreground">
                    {roleLabels[s.role] ?? s.role}
                  </span>
                </div>
                <div className="flex items-center gap-3 text-xs text-muted-foreground">
                  {s.company && <span>{s.company}</span>}
                  {s.email && (
                    <span className="flex items-center gap-1">
                      <Mail className="h-2.5 w-2.5" />{s.email}
                    </span>
                  )}
                  {s.phone && (
                    <span className="flex items-center gap-1">
                      <Phone className="h-2.5 w-2.5" />{s.phone}
                    </span>
                  )}
                </div>
              </div>
              <Button
                variant="ghost"
                size="icon"
                className="h-6 w-6 opacity-0 group-hover:opacity-100"
                onClick={() => deleteMutation.mutate(s.id)}
              >
                <Trash2 className="h-3 w-3 text-destructive" />
              </Button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 3: Create activity entry component**

Create `roi-plus/components/modules/deals/activity-entry.tsx`:

```typescript
import { Sparkles, User, Settings } from "lucide-react";
import type { Database } from "@/types/database";

type Activity = Database["public"]["Tables"]["activities"]["Row"];

const typeLabels: Record<string, string> = {
  note: "Note",
  email: "Email",
  text: "Text",
  call: "Call",
  milestone_update: "Milestone",
  jarvis_alert: "Jarvis",
  document_upload: "Document",
  status_change: "Status",
};

interface ActivityEntryProps {
  activity: Activity;
}

export function ActivityEntry({ activity }: ActivityEntryProps) {
  const AuthorIcon =
    activity.author_type === "jarvis" ? Sparkles :
    activity.author_type === "system" ? Settings : User;

  const timeStr = new Date(activity.created_at).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });

  return (
    <div className="flex gap-3 py-2">
      <div className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-muted">
        <AuthorIcon className="h-3 w-3 text-muted-foreground" />
      </div>
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2">
          <span className="rounded bg-muted px-1.5 py-0.5 text-[10px] text-muted-foreground">
            {typeLabels[activity.activity_type] ?? activity.activity_type}
          </span>
          <span className="text-[10px] text-muted-foreground">{timeStr}</span>
        </div>
        {activity.content && (
          <p className="mt-0.5 text-sm">{activity.content}</p>
        )}
      </div>
    </div>
  );
}
```

- [ ] **Step 4: Create the add note form**

Create `roi-plus/components/modules/deals/add-note-form.tsx`:

```typescript
"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { useAddNote } from "@/hooks/use-activities";
import { Send } from "lucide-react";

interface AddNoteFormProps {
  entityType: "deal" | "contact";
  entityId: string;
}

export function AddNoteForm({ entityType, entityId }: AddNoteFormProps) {
  const [content, setContent] = useState("");
  const addNote = useAddNote(entityType, entityId);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!content.trim()) return;

    addNote.mutate(content.trim(), {
      onSuccess: () => setContent(""),
    });
  }

  return (
    <form onSubmit={handleSubmit} className="flex gap-2">
      <input
        type="text"
        placeholder="Add a note..."
        value={content}
        onChange={(e) => setContent(e.target.value)}
        className="flex-1 rounded-lg border bg-background px-3 py-2 text-sm outline-none focus:ring-1 focus:ring-ring"
      />
      <Button type="submit" size="icon" disabled={addNote.isPending || !content.trim()}>
        <Send className="h-4 w-4" />
      </Button>
    </form>
  );
}
```

- [ ] **Step 5: Create the activity feed**

Create `roi-plus/components/modules/deals/activity-feed.tsx`:

```typescript
"use client";

import { useActivities } from "@/hooks/use-activities";
import { ActivityEntry } from "@/components/modules/deals/activity-entry";
import { AddNoteForm } from "@/components/modules/deals/add-note-form";
import { Skeleton } from "@/components/ui/skeleton";
import { ScrollArea } from "@/components/ui/scroll-area";

interface ActivityFeedProps {
  entityType: "deal" | "contact";
  entityId: string;
}

export function ActivityFeed({ entityType, entityId }: ActivityFeedProps) {
  const { data: activities, isLoading } = useActivities(entityType, entityId);

  return (
    <div>
      <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-muted-foreground">
        Activity
      </h2>

      <AddNoteForm entityType={entityType} entityId={entityId} />

      <ScrollArea className="mt-3 max-h-[400px]">
        {isLoading ? (
          <div className="space-y-2">
            {Array.from({ length: 4 }).map((_, i) => (
              <Skeleton key={i} className="h-10 w-full" />
            ))}
          </div>
        ) : !activities || activities.length === 0 ? (
          <p className="py-4 text-center text-xs text-muted-foreground">
            No activity yet.
          </p>
        ) : (
          <div className="divide-y">
            {activities.map((activity) => (
              <ActivityEntry key={activity.id} activity={activity} />
            ))}
          </div>
        )}
      </ScrollArea>
    </div>
  );
}
```

- [ ] **Step 6: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 7: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/
git commit -m "feat: add stakeholder panel and activity feed with note input"
```

---

### Task 9: Calendar .ics Generation

**Files:**
- Create: `roi-plus/lib/calendar/ics.ts`
- Create: `roi-plus/app/api/deals/[id]/milestones/[milestoneId]/calendar/route.ts`

- [ ] **Step 1: Create the .ics generator**

Create `roi-plus/lib/calendar/ics.ts`:

```typescript
interface IcsEvent {
  title: string;
  date: string; // YYYY-MM-DD
  description?: string;
  location?: string;
  reminders?: { daysBefore: number }[];
}

export function generateIcs(event: IcsEvent): string {
  const dateFormatted = event.date.replace(/-/g, "");

  const alarms = (event.reminders ?? [{ daysBefore: 3 }, { daysBefore: 1 }, { daysBefore: 0 }])
    .map((r) => {
      const trigger = r.daysBefore === 0 ? "PT0S" : `-P${r.daysBefore}D`;
      return [
        "BEGIN:VALARM",
        `TRIGGER:${trigger}`,
        "ACTION:DISPLAY",
        `DESCRIPTION:${event.title} reminder`,
        "END:VALARM",
      ].join("\r\n");
    })
    .join("\r\n");

  const lines = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//ROI+//Deal Milestones//EN",
    "CALSCALE:GREGORIAN",
    "METHOD:PUBLISH",
    "BEGIN:VEVENT",
    `DTSTART;VALUE=DATE:${dateFormatted}`,
    `DTEND;VALUE=DATE:${dateFormatted}`,
    `SUMMARY:${escapeIcs(event.title)}`,
    event.description ? `DESCRIPTION:${escapeIcs(event.description)}` : "",
    event.location ? `LOCATION:${escapeIcs(event.location)}` : "",
    `UID:${crypto.randomUUID()}@roi-plus`,
    `DTSTAMP:${new Date().toISOString().replace(/[-:]/g, "").split(".")[0]}Z`,
    alarms,
    "END:VEVENT",
    "END:VCALENDAR",
  ]
    .filter(Boolean)
    .join("\r\n");

  return lines;
}

function escapeIcs(text: string): string {
  return text.replace(/[\\;,\n]/g, (match) => {
    if (match === "\n") return "\\n";
    return `\\${match}`;
  });
}
```

- [ ] **Step 2: Create the calendar download API route**

Create `roi-plus/app/api/deals/[id]/milestones/[milestoneId]/calendar/route.ts`:

```typescript
import { NextResponse } from "next/server";
import { createServerSupabaseClient } from "@/lib/supabase/server";
import { generateIcs } from "@/lib/calendar/ics";

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ id: string; milestoneId: string }> }
) {
  const { id: dealId, milestoneId } = await params;
  const supabase = await createServerSupabaseClient();

  // Fetch milestone with deal info
  const { data: milestone, error: milestoneError } = await supabase
    .from("deal_milestones")
    .select("*, deal:deals(property_address, city, state)")
    .eq("id", milestoneId)
    .single();

  if (milestoneError || !milestone) {
    return NextResponse.json({ error: "Milestone not found" }, { status: 404 });
  }

  if (!milestone.milestone_date) {
    return NextResponse.json({ error: "Milestone has no date set" }, { status: 400 });
  }

  const deal = milestone.deal as { property_address: string; city: string | null; state: string | null } | null;

  const icsContent = generateIcs({
    title: `${milestone.label} — ${deal?.property_address ?? "Deal"}`,
    date: milestone.milestone_date,
    description: milestone.notes ?? `Deal milestone: ${milestone.label}`,
    location: deal ? `${deal.property_address}, ${deal.city ?? ""} ${deal.state ?? ""}`.trim() : undefined,
  });

  return new NextResponse(icsContent, {
    headers: {
      "Content-Type": "text/calendar; charset=utf-8",
      "Content-Disposition": `attachment; filename="${milestone.label.replace(/\s+/g, "-")}.ics"`,
    },
  });
}
```

- [ ] **Step 3: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 4: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/
git commit -m "feat: add .ics calendar generation and download API for milestones"
```

---

### Task 10: Client Portal (Public)

**Files:**
- Create: `roi-plus/components/modules/deals/client-portal-view.tsx`
- Create: `roi-plus/app/portal/[slug]/page.tsx`

- [ ] **Step 1: Create the client portal view component**

Create `roi-plus/components/modules/deals/client-portal-view.tsx`:

```typescript
interface PortalMilestone {
  label: string;
  milestone_date: string | null;
  status: string;
  sort_order: number;
}

interface ClientPortalViewProps {
  deal: {
    property_address: string;
    city: string | null;
    state: string | null;
    zip: string | null;
    type: string;
    status: string;
    projected_close_date: string | null;
    agent: { full_name: string | null; email: string | null; phone: string | null } | null;
    milestones: PortalMilestone[];
  };
}

export function ClientPortalView({ deal }: ClientPortalViewProps) {
  const completedCount = deal.milestones.filter((m) => m.status === "complete").length;
  const totalCount = deal.milestones.length;
  const progressPct = totalCount > 0 ? Math.round((completedCount / totalCount) * 100) : 0;

  return (
    <div className="mx-auto max-w-xl space-y-8 p-6">
      {/* Header */}
      <div className="text-center">
        <h1 className="text-2xl font-semibold">{deal.property_address}</h1>
        <p className="text-sm text-muted-foreground">
          {[deal.city, deal.state, deal.zip].filter(Boolean).join(", ")}
        </p>
      </div>

      {/* Progress */}
      <div className="space-y-2">
        <div className="flex justify-between text-sm">
          <span className="text-muted-foreground">Progress</span>
          <span className="font-medium">{progressPct}%</span>
        </div>
        <div className="h-2 overflow-hidden rounded-full bg-muted">
          <div
            className="h-full rounded-full bg-primary transition-all"
            style={{ width: `${progressPct}%` }}
          />
        </div>
        <p className="text-xs text-muted-foreground">
          {completedCount} of {totalCount} milestones complete
        </p>
      </div>

      {/* Close date */}
      {deal.projected_close_date && (
        <div className="rounded-lg border p-4 text-center">
          <div className="text-xs text-muted-foreground">Projected Close</div>
          <div className="mt-1 text-lg font-semibold">
            {new Date(deal.projected_close_date).toLocaleDateString("en-US", {
              month: "long", day: "numeric", year: "numeric",
            })}
          </div>
        </div>
      )}

      {/* Milestones */}
      <div className="space-y-3">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
          Milestones
        </h2>
        {deal.milestones
          .sort((a, b) => a.sort_order - b.sort_order)
          .map((m, i) => (
            <div key={i} className="flex items-center gap-3">
              <div
                className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs ${
                  m.status === "complete"
                    ? "bg-primary text-primary-foreground"
                    : "border border-border text-muted-foreground"
                }`}
              >
                {m.status === "complete" ? "✓" : i + 1}
              </div>
              <div className="flex-1">
                <span className={`text-sm ${m.status === "complete" ? "text-muted-foreground line-through" : "font-medium"}`}>
                  {m.label}
                </span>
              </div>
              {m.milestone_date && (
                <span className="text-xs text-muted-foreground">{m.milestone_date}</span>
              )}
            </div>
          ))}
      </div>

      {/* Agent contact */}
      {deal.agent && (
        <div className="rounded-lg border p-4 text-center">
          <div className="text-xs text-muted-foreground">Your Agent</div>
          <div className="mt-1 font-medium">{deal.agent.full_name ?? "Agent"}</div>
          <div className="mt-1 text-sm text-muted-foreground">
            {deal.agent.email && <span>{deal.agent.email}</span>}
            {deal.agent.email && deal.agent.phone && <span> · </span>}
            {deal.agent.phone && <span>{deal.agent.phone}</span>}
          </div>
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 2: Create the public portal page**

Create `roi-plus/app/portal/[slug]/page.tsx`:

```typescript
import { createServerSupabaseClient } from "@/lib/supabase/server";
import { ClientPortalView } from "@/components/modules/deals/client-portal-view";
import { notFound } from "next/navigation";

export default async function PortalPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const supabase = await createServerSupabaseClient();

  const { data: deal, error } = await supabase
    .from("deals")
    .select(`
      property_address, city, state, zip, type, status,
      projected_close_date,
      agent:users(full_name, email, phone),
      milestones:deal_milestones(label, milestone_date, status, sort_order)
    `)
    .eq("client_portal_slug", slug)
    .single();

  if (error || !deal) {
    notFound();
  }

  return (
    <div className="min-h-screen bg-background">
      <ClientPortalView deal={deal as any} />
    </div>
  );
}
```

Note: The portal is a server component that fetches data at request time. It uses `createServerSupabaseClient` which runs with the user's session — but the portal URL is public (in the proxy/middleware, `/portal` is in the public paths list). The RLS query will need the service role for unauthenticated access. We need to handle this.

**IMPORTANT:** The current server client uses the anon key. For the portal (public, no auth), we need a service role client. Create a helper:

Create or update to add this function to `roi-plus/lib/supabase/server.ts`:

```typescript
export function createServiceRoleClient() {
  return createServerClient<Database>(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.SUPABASE_SERVICE_ROLE_KEY!,
    {
      cookies: {
        getAll: () => [],
        setAll: () => {},
      },
    }
  );
}
```

Then use `createServiceRoleClient()` instead of `createServerSupabaseClient()` in the portal page.

- [ ] **Step 3: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 4: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/
git commit -m "feat: add public client portal with progress bar and milestone list"
```

---

### Task 11: Push + Deploy + Smoke Test

**Files:** None (integration verification)

- [ ] **Step 1: Push all Phase 2 changes**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git push
```

- [ ] **Step 2: Wait for Vercel to deploy**

Check the Vercel dashboard for the deployment status. Wait until it shows "Ready."

- [ ] **Step 3: Smoke test on production**

Test on the Vercel URL:

1. Sign in at `/login`
2. Navigate to `/deals` — should show empty state with "New Deal" button
3. Click "New Deal" — fill out the form with a test deal:
   - Type: Buyer
   - Address: 1234 Dyer St
   - City: El Paso, State: TX, ZIP: 79903
   - Contract price: 350000
   - Contract date: today
   - Close date: 30 days from now
4. Submit → should redirect to deal detail page
5. Verify milestones loaded (12 buyer milestones auto-created)
6. Click "Complete" on a milestone → should toggle to complete
7. Add a custom milestone → should appear at the bottom
8. Add a stakeholder (Lender, "ABC Mortgage") → should appear in panel
9. Add a note → should appear in activity feed
10. Copy the deal's portal URL → visit it in an incognito window → should show public progress view

- [ ] **Step 4: Fix any issues found and push**

```bash
git add roi-plus/ && git commit -m "fix: address issues from Phase 2 smoke test" && git push
```
