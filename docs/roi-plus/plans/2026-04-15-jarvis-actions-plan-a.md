# Jarvis Action Executor — Implementation Plan (Plan A)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Wire Jarvis to execute 24 core actions (deals, contacts, tasks, intelligence, general) through voice and text. Agent speaks → Jarvis understands → executes → confirms. Messaging, calendar, and outreach actions deferred to Plans B-D.

**Architecture:** Central action executor with handler registry pattern. Claude-powered `/api/jarvis/chat` endpoint parses voice transcripts into structured actions. ElevenLabs client tools connect voice to the chat API. Existing Supabase mutations reused for deal operations; new CRUD layers for contacts and tasks.

**Tech Stack:** Existing Next.js 16 + Supabase + @anthropic-ai/sdk + @elevenlabs/react stack. No new dependencies.

**Builds on:** Phase 1 (foundation), Phase 2 (deal CRUD), Phase 3 (Jarvis intelligence + voice UI). Spec: `docs/superpowers/specs/2026-04-15-jarvis-actions-design.md`

---

## File Structure (Plan A additions)

```
roi-plus/
├── app/api/jarvis/
│   └── chat/route.ts                    # POST — conversational chat endpoint
├── lib/
│   ├── jarvis/
│   │   ├── action-types.ts              # ActionResult, ActionContext, ActionHandler types
│   │   ├── action-executor.ts           # Central dispatcher + registry
│   │   ├── deal-resolver.ts             # Fuzzy deal/contact search by name or address
│   │   ├── voice-prompts.ts             # NEW — comprehensive 37-action system prompt
│   │   └── handlers/
│   │       ├── deal-handlers.ts         # 10 deal actions (wraps existing mutations)
│   │       ├── contact-handlers.ts      # 5 contact actions (new CRUD)
│   │       ├── task-handlers.ts         # 4 task actions (new CRUD)
│   │       ├── intel-handlers.ts        # 4 intelligence actions (wraps insight generator)
│   │       └── general-handlers.ts      # 2 general actions (Claude passthrough)
│   ├── contacts/
│   │   ├── queries.ts                   # Contact query functions
│   │   └── actions.ts                   # Contact mutation functions
│   └── tasks/
│       ├── queries.ts                   # Task query functions
│       └── actions.ts                   # Task mutation functions
├── hooks/
│   ├── use-contacts.ts                  # Contact TanStack Query hooks
│   └── use-tasks.ts                     # Task TanStack Query hooks
└── components/modules/jarvis/
    └── jarvis-voice.tsx                 # MODIFIED — add client tools for action execution
```

---

### Task 1: Action Types + Executor Shell

**Files:**
- Create: `roi-plus/lib/jarvis/action-types.ts`
- Create: `roi-plus/lib/jarvis/action-executor.ts`

- [ ] **Step 1: Create the action types**

Create `roi-plus/lib/jarvis/action-types.ts`:

```typescript
import type { SupabaseClient } from "@supabase/supabase-js";
import type { Database } from "@/types/database";

export interface ActionContext {
  userId: string;
  organizationId: string;
  supabase: SupabaseClient<Database>;
}

export interface ActionResult {
  success: boolean;
  message: string;
  data?: Record<string, unknown>;
  follow_up?: string;
}

export type ActionHandler = (
  data: Record<string, unknown>,
  context: ActionContext
) => Promise<ActionResult>;
```

- [ ] **Step 2: Create the executor shell**

Create `roi-plus/lib/jarvis/action-executor.ts`:

```typescript
import type { ActionHandler, ActionContext, ActionResult } from "@/lib/jarvis/action-types";

const actionRegistry: Record<string, ActionHandler> = {};

export function registerAction(name: string, handler: ActionHandler): void {
  actionRegistry[name] = handler;
}

export function getRegisteredActions(): string[] {
  return Object.keys(actionRegistry);
}

export async function executeAction(
  actionType: string,
  data: Record<string, unknown>,
  context: ActionContext
): Promise<ActionResult> {
  const handler = actionRegistry[actionType];

  if (!handler) {
    return {
      success: false,
      message: `Unknown action: ${actionType}. I can help with: ${Object.keys(actionRegistry).join(", ")}`,
    };
  }

  try {
    return await handler(data, context);
  } catch (error) {
    console.error(`Action ${actionType} failed:`, error);
    return {
      success: false,
      message: `Sorry, that action failed: ${error instanceof Error ? error.message : "Unknown error"}`,
    };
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
git add roi-plus/lib/jarvis/action-types.ts roi-plus/lib/jarvis/action-executor.ts
git commit -m "feat: add action executor shell with registry pattern"
```

---

### Task 2: Deal Resolver (Fuzzy Search)

**Files:**
- Create: `roi-plus/lib/jarvis/deal-resolver.ts`

- [ ] **Step 1: Create the deal resolver**

Create `roi-plus/lib/jarvis/deal-resolver.ts`:

```typescript
import type { ActionContext } from "@/lib/jarvis/action-types";

interface DealSummary {
  id: string;
  property_address: string;
  client_name: string;
  status: string;
}

type ResolveResult =
  | { found: true; deal_id: string; property_address: string }
  | { found: false; ambiguous: true; matches: DealSummary[] }
  | { found: false; ambiguous: false };

export async function resolveDeal(
  data: Record<string, unknown>,
  context: ActionContext
): Promise<ResolveResult> {
  // If deal_id provided, verify it exists
  if (data.deal_id && typeof data.deal_id === "string") {
    const { data: deal } = await context.supabase
      .from("deals")
      .select("id, property_address")
      .eq("id", data.deal_id)
      .eq("organization_id", context.organizationId)
      .single();

    if (deal) {
      return { found: true, deal_id: deal.id, property_address: deal.property_address };
    }
  }

  // Search by deal_search term (address or client name)
  const searchTerm = (data.deal_search as string) ?? "";
  if (!searchTerm) {
    return { found: false, ambiguous: false };
  }

  // Search by address
  const { data: addressMatches } = await context.supabase
    .from("deals")
    .select("id, property_address, status, client_contact_id")
    .eq("organization_id", context.organizationId)
    .ilike("property_address", `%${searchTerm}%`)
    .limit(5);

  // Search by client name (join contacts)
  const { data: clientMatches } = await context.supabase
    .from("deals")
    .select("id, property_address, status, client_contact_id, client:contacts!client_contact_id(first_name, last_name)")
    .eq("organization_id", context.organizationId)
    .limit(20);

  // Filter client matches by name
  const nameMatches = (clientMatches ?? []).filter((d) => {
    const client = d.client as unknown as { first_name: string; last_name: string | null } | null;
    if (!client) return false;
    const fullName = `${client.first_name} ${client.last_name ?? ""}`.toLowerCase();
    return fullName.includes(searchTerm.toLowerCase());
  });

  // Combine and deduplicate
  const allMatches = new Map<string, DealSummary>();
  for (const deal of [...(addressMatches ?? []), ...nameMatches]) {
    if (!allMatches.has(deal.id)) {
      const client = (deal as any).client as { first_name: string; last_name: string | null } | null;
      allMatches.set(deal.id, {
        id: deal.id,
        property_address: deal.property_address,
        client_name: client ? `${client.first_name} ${client.last_name ?? ""}`.trim() : "Unknown",
        status: deal.status,
      });
    }
  }

  const matches = Array.from(allMatches.values());

  if (matches.length === 1) {
    return { found: true, deal_id: matches[0].id, property_address: matches[0].property_address };
  }

  if (matches.length > 1) {
    return { found: false, ambiguous: true, matches };
  }

  return { found: false, ambiguous: false };
}

export async function resolveContact(
  data: Record<string, unknown>,
  context: ActionContext
): Promise<{ found: true; contact_id: string; name: string } | { found: false; matches?: Array<{ id: string; name: string }> }> {
  if (data.contact_id && typeof data.contact_id === "string") {
    const { data: contact } = await context.supabase
      .from("contacts")
      .select("id, first_name, last_name")
      .eq("id", data.contact_id)
      .eq("organization_id", context.organizationId)
      .single();

    if (contact) {
      return { found: true, contact_id: contact.id, name: `${contact.first_name} ${contact.last_name ?? ""}`.trim() };
    }
  }

  const searchTerm = (data.contact_search as string) ?? (data.name as string) ?? "";
  if (!searchTerm) return { found: false };

  const { data: contacts } = await context.supabase
    .from("contacts")
    .select("id, first_name, last_name")
    .eq("organization_id", context.organizationId)
    .or(`first_name.ilike.%${searchTerm}%,last_name.ilike.%${searchTerm}%`)
    .limit(5);

  if (!contacts || contacts.length === 0) return { found: false };
  if (contacts.length === 1) {
    return { found: true, contact_id: contacts[0].id, name: `${contacts[0].first_name} ${contacts[0].last_name ?? ""}`.trim() };
  }

  return {
    found: false,
    matches: contacts.map((c) => ({ id: c.id, name: `${c.first_name} ${c.last_name ?? ""}`.trim() })),
  };
}
```

- [ ] **Step 2: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 3: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/lib/jarvis/deal-resolver.ts
git commit -m "feat: add deal and contact fuzzy resolver for voice commands"
```

---

### Task 3: Contact CRUD Layer

**Files:**
- Create: `roi-plus/lib/contacts/queries.ts`
- Create: `roi-plus/lib/contacts/actions.ts`
- Create: `roi-plus/hooks/use-contacts.ts`

- [ ] **Step 1: Create contact queries**

Create `roi-plus/lib/contacts/queries.ts`:

```typescript
import { createClient } from "@/lib/supabase/client";

export async function fetchContacts(filters?: { stage?: string; source?: string; search?: string }) {
  const supabase = createClient();

  let query = supabase
    .from("contacts")
    .select("*")
    .order("created_at", { ascending: false });

  if (filters?.stage && filters.stage !== "all") {
    query = query.eq("stage", filters.stage);
  }
  if (filters?.source) {
    query = query.eq("source", filters.source);
  }
  if (filters?.search) {
    query = query.or(`first_name.ilike.%${filters.search}%,last_name.ilike.%${filters.search}%,email.ilike.%${filters.search}%`);
  }

  const { data, error } = await query.limit(100);
  if (error) throw error;
  return data;
}

export async function fetchContact(id: string) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("contacts")
    .select("*")
    .eq("id", id)
    .single();
  if (error) throw error;
  return data;
}
```

- [ ] **Step 2: Create contact actions**

Create `roi-plus/lib/contacts/actions.ts`:

```typescript
import { createClient } from "@/lib/supabase/client";

export async function createContact(input: {
  organization_id: string;
  first_name: string;
  last_name?: string | null;
  email?: string | null;
  phone?: string | null;
  type?: "lead" | "client" | "past_client" | "sphere" | "vendor";
  source?: "zillow" | "realtor" | "sphere" | "referral" | "fsbo" | "expired" | "manual" | "other" | null;
  stage?: "new" | "hot" | "warm" | "nurture" | "archive" | "client" | "past_client";
  tags?: string[];
}) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("contacts")
    .insert({
      organization_id: input.organization_id,
      first_name: input.first_name,
      last_name: input.last_name ?? null,
      email: input.email ?? null,
      phone: input.phone ?? null,
      type: input.type ?? "lead",
      source: input.source ?? "manual",
      stage: input.stage ?? "new",
      tags: input.tags ?? [],
    })
    .select()
    .single();
  if (error) throw error;
  return data;
}

export async function updateContact(id: string, input: {
  first_name?: string;
  last_name?: string | null;
  email?: string | null;
  phone?: string | null;
  type?: "lead" | "client" | "past_client" | "sphere" | "vendor";
  stage?: "new" | "hot" | "warm" | "nurture" | "archive" | "client" | "past_client";
  tags?: string[];
  last_contacted_at?: string | null;
  next_follow_up_at?: string | null;
}) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("contacts")
    .update(input)
    .eq("id", id)
    .select()
    .single();
  if (error) throw error;
  return data;
}
```

- [ ] **Step 3: Create contact hooks**

Create `roi-plus/hooks/use-contacts.ts`:

```typescript
"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchContacts, fetchContact } from "@/lib/contacts/queries";
import { createContact, updateContact } from "@/lib/contacts/actions";
import { useAuth } from "@/components/providers/auth-provider";
import { useUser } from "@/hooks/use-user";
import { toast } from "sonner";

export function useContacts(filters?: { stage?: string; source?: string; search?: string }) {
  return useQuery({
    queryKey: ["contacts", filters],
    queryFn: () => fetchContacts(filters),
  });
}

export function useContact(id: string) {
  return useQuery({
    queryKey: ["contact", id],
    queryFn: () => fetchContact(id),
    enabled: !!id,
  });
}

export function useCreateContact() {
  const queryClient = useQueryClient();
  const { data: profile } = useUser();

  return useMutation({
    mutationFn: (input: Parameters<typeof createContact>[0]) => {
      if (!profile?.organization_id) throw new Error("Not authenticated");
      return createContact({ ...input, organization_id: profile.organization_id });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["contacts"] });
      toast.success("Contact created");
    },
    onError: (error: Error) => toast.error(error.message),
  });
}

export function useUpdateContact() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ id, input }: { id: string; input: Parameters<typeof updateContact>[1] }) =>
      updateContact(id, input),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["contacts"] });
      queryClient.invalidateQueries({ queryKey: ["contact", data.id] });
      toast.success("Contact updated");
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
git add roi-plus/lib/contacts/ roi-plus/hooks/use-contacts.ts
git commit -m "feat: add contact CRUD layer — queries, actions, and hooks"
```

---

### Task 4: Task CRUD Layer

**Files:**
- Create: `roi-plus/lib/tasks/queries.ts`
- Create: `roi-plus/lib/tasks/actions.ts`
- Create: `roi-plus/hooks/use-tasks.ts`

- [ ] **Step 1: Create task queries**

Create `roi-plus/lib/tasks/queries.ts`:

```typescript
import { createClient } from "@/lib/supabase/client";

export async function fetchTasks(filters?: { status?: string; dueDate?: string }) {
  const supabase = createClient();

  let query = supabase
    .from("tasks")
    .select("*")
    .order("due_date", { ascending: true, nullsFirst: false });

  if (filters?.status && filters.status !== "all") {
    query = query.eq("status", filters.status);
  }
  if (filters?.dueDate) {
    query = query.lte("due_date", filters.dueDate);
  }

  const { data, error } = await query.limit(50);
  if (error) throw error;
  return data;
}

export async function fetchTasksForToday(userId: string) {
  const supabase = createClient();
  const today = new Date().toISOString().split("T")[0];

  const { data, error } = await supabase
    .from("tasks")
    .select("*")
    .eq("user_id", userId)
    .eq("status", "pending")
    .lte("due_date", today)
    .order("due_date", { ascending: true });

  if (error) throw error;
  return data;
}
```

- [ ] **Step 2: Create task actions**

Create `roi-plus/lib/tasks/actions.ts`:

```typescript
import { createClient } from "@/lib/supabase/client";

export async function createTask(input: {
  organization_id: string;
  user_id: string;
  title: string;
  description?: string | null;
  source?: "manual" | "jarvis" | "workflow";
  related_entity_type?: string | null;
  related_entity_id?: string | null;
  due_date?: string | null;
}) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("tasks")
    .insert({
      organization_id: input.organization_id,
      user_id: input.user_id,
      title: input.title,
      description: input.description ?? null,
      source: input.source ?? "manual",
      related_entity_type: input.related_entity_type ?? null,
      related_entity_id: input.related_entity_id ?? null,
      due_date: input.due_date ?? null,
      status: "pending",
    })
    .select()
    .single();
  if (error) throw error;
  return data;
}

export async function completeTask(id: string) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("tasks")
    .update({ status: "completed", completed_at: new Date().toISOString() })
    .eq("id", id)
    .select()
    .single();
  if (error) throw error;
  return data;
}

export async function dismissTask(id: string) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("tasks")
    .update({ status: "dismissed" })
    .eq("id", id)
    .select()
    .single();
  if (error) throw error;
  return data;
}
```

- [ ] **Step 3: Create task hooks**

Create `roi-plus/hooks/use-tasks.ts`:

```typescript
"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchTasks, fetchTasksForToday } from "@/lib/tasks/queries";
import { createTask, completeTask, dismissTask } from "@/lib/tasks/actions";
import { useAuth } from "@/components/providers/auth-provider";
import { useUser } from "@/hooks/use-user";
import { toast } from "sonner";

export function useTasks(filters?: { status?: string; dueDate?: string }) {
  return useQuery({
    queryKey: ["tasks", filters],
    queryFn: () => fetchTasks(filters),
  });
}

export function useTodaysTasks() {
  const { user } = useAuth();
  return useQuery({
    queryKey: ["tasks", "today", user?.id],
    queryFn: () => fetchTasksForToday(user!.id),
    enabled: !!user,
  });
}

export function useCreateTask() {
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const { data: profile } = useUser();

  return useMutation({
    mutationFn: (input: { title: string; description?: string; due_date?: string; related_entity_type?: string; related_entity_id?: string }) => {
      if (!user?.id || !profile?.organization_id) throw new Error("Not authenticated");
      return createTask({
        organization_id: profile.organization_id,
        user_id: user.id,
        source: "jarvis",
        ...input,
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["tasks"] });
      toast.success("Task created");
    },
    onError: (error: Error) => toast.error(error.message),
  });
}

export function useCompleteTask() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => completeTask(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["tasks"] });
      toast.success("Task completed");
    },
    onError: (error: Error) => toast.error(error.message),
  });
}

export function useDismissTask() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => dismissTask(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["tasks"] });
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
git add roi-plus/lib/tasks/ roi-plus/hooks/use-tasks.ts
git commit -m "feat: add task CRUD layer — queries, actions, and hooks"
```

---

### Task 5: Handler Modules (Deal + Contact + Task + Intel + General)

**Files:**
- Create: `roi-plus/lib/jarvis/handlers/deal-handlers.ts`
- Create: `roi-plus/lib/jarvis/handlers/contact-handlers.ts`
- Create: `roi-plus/lib/jarvis/handlers/task-handlers.ts`
- Create: `roi-plus/lib/jarvis/handlers/intel-handlers.ts`
- Create: `roi-plus/lib/jarvis/handlers/general-handlers.ts`

This is the largest task. Each handler is a thin wrapper that calls existing CRUD functions with the context from the action executor.

- [ ] **Step 1: Create deal handlers**

Create `roi-plus/lib/jarvis/handlers/deal-handlers.ts`:

```typescript
import type { ActionHandler, ActionResult } from "@/lib/jarvis/action-types";
import { resolveDeal } from "@/lib/jarvis/deal-resolver";
import { registerAction } from "@/lib/jarvis/action-executor";

const handleCreateDeal: ActionHandler = async (data, context) => {
  const clientFirstName = data.client_first_name as string;
  if (!clientFirstName) return { success: false, message: "I need the client's name to create a deal." };

  const address = data.property_address as string;
  if (!address) return { success: false, message: "I need the property address to create a deal." };

  // Create contact first
  const { data: contact, error: contactError } = await context.supabase
    .from("contacts")
    .insert({
      organization_id: context.organizationId,
      first_name: clientFirstName,
      last_name: (data.client_last_name as string) ?? null,
      type: "client",
      stage: "client",
      source: "manual",
    })
    .select()
    .single();

  if (contactError) return { success: false, message: `Failed to create contact: ${contactError.message}` };

  // Create the deal
  const dealType = (data.type as "buyer" | "seller" | "dual") ?? "buyer";
  const { data: deal, error: dealError } = await context.supabase
    .from("deals")
    .insert({
      organization_id: context.organizationId,
      agent_id: context.userId,
      type: dealType,
      property_address: address,
      city: (data.city as string) ?? null,
      state: (data.state as string) ?? null,
      zip: (data.zip as string) ?? null,
      contract_price: data.contract_price ? Number(data.contract_price) : null,
      projected_close_date: (data.projected_close_date as string) ?? null,
      contract_date: (data.contract_date as string) ?? null,
      client_contact_id: contact.id,
      client_portal_slug: Math.random().toString(36).substring(2, 10) + Date.now().toString(36),
    })
    .select()
    .single();

  if (dealError) return { success: false, message: `Failed to create deal: ${dealError.message}` };

  // Create milestone templates
  const { getMilestoneTemplates } = await import("@/lib/deals/milestones");
  const templates = getMilestoneTemplates(dealType);
  if (templates.length > 0) {
    await context.supabase.from("deal_milestones").insert(
      templates.map((t) => ({ deal_id: deal.id, name: t.name, label: t.label, sort_order: t.sort_order, is_custom: false }))
    );
  }

  // Log activity
  await context.supabase.from("activities").insert({
    organization_id: context.organizationId,
    entity_type: "deal",
    entity_id: deal.id,
    activity_type: "status_change",
    content: `Deal created for ${clientFirstName} at ${address}`,
    author_type: "jarvis",
    author_id: context.userId,
  });

  const price = data.contract_price ? ` at $${Number(data.contract_price).toLocaleString()}` : "";
  return {
    success: true,
    message: `Deal created! ${clientFirstName}, ${dealType}, ${address}${price}. ${templates.length} milestones set up.`,
    data: { deal_id: deal.id },
  };
};

const handleUpdateDeal: ActionHandler = async (data, context) => {
  const resolved = await resolveDeal(data, context);
  if (!resolved.found) {
    if ("ambiguous" in resolved && resolved.ambiguous) {
      return { success: false, message: `I found multiple deals: ${resolved.matches.map((m) => m.property_address).join(", ")}. Which one?` };
    }
    return { success: false, message: "I couldn't find that deal. Can you be more specific?" };
  }

  const updates: Record<string, unknown> = {};
  if (data.contract_price) updates.contract_price = Number(data.contract_price);
  if (data.projected_close_date) updates.projected_close_date = data.projected_close_date;
  if (data.contract_date) updates.contract_date = data.contract_date;
  if (data.status) updates.status = data.status;
  if (data.city) updates.city = data.city;
  if (data.state) updates.state = data.state;
  if (data.zip) updates.zip = data.zip;

  if (Object.keys(updates).length === 0) {
    return { success: false, message: "What would you like to update on this deal?" };
  }

  const { error } = await context.supabase.from("deals").update(updates).eq("id", resolved.deal_id);
  if (error) return { success: false, message: `Update failed: ${error.message}` };

  return { success: true, message: `Updated ${resolved.property_address}.`, data: { deal_id: resolved.deal_id } };
};

const handleGetDealStatus: ActionHandler = async (data, context) => {
  const resolved = await resolveDeal(data, context);
  if (!resolved.found) {
    if ("ambiguous" in resolved && resolved.ambiguous) {
      return { success: false, message: `I found multiple deals: ${resolved.matches.map((m) => m.property_address).join(", ")}. Which one?` };
    }
    return { success: false, message: "I couldn't find that deal." };
  }

  const { data: deal } = await context.supabase.from("deals").select("*").eq("id", resolved.deal_id).single();
  if (!deal) return { success: false, message: "Deal not found." };

  const { data: milestones } = await context.supabase
    .from("deal_milestones").select("label, status, milestone_date")
    .eq("deal_id", deal.id).order("sort_order", { ascending: true });

  const complete = milestones?.filter((m) => m.status === "complete").length ?? 0;
  const total = milestones?.length ?? 0;
  const overdue = milestones?.filter((m) => m.status === "overdue").length ?? 0;
  const nextUp = milestones?.find((m) => m.status === "upcoming" && m.milestone_date);
  const price = deal.contract_price ? `$${Number(deal.contract_price).toLocaleString()}` : "no price set";

  let statusMsg = `${deal.property_address}: ${deal.status}, health ${deal.health_score ?? 100}, ${price}. ${complete}/${total} milestones done.`;
  if (overdue > 0) statusMsg += ` ${overdue} overdue!`;
  if (nextUp) statusMsg += ` Next: ${nextUp.label} on ${nextUp.milestone_date}.`;

  return { success: true, message: statusMsg, data: { deal_id: deal.id } };
};

const handleSearchDeals: ActionHandler = async (data, context) => {
  const query = (data.query as string) ?? "";
  const statusFilter = data.status as string;

  let dbQuery = context.supabase
    .from("deals")
    .select("id, property_address, status, health_score, contract_price")
    .eq("organization_id", context.organizationId)
    .order("health_score", { ascending: true })
    .limit(10);

  if (statusFilter && statusFilter !== "all") {
    dbQuery = dbQuery.eq("status", statusFilter);
  }
  if (query) {
    dbQuery = dbQuery.ilike("property_address", `%${query}%`);
  }

  const { data: deals } = await dbQuery;
  if (!deals || deals.length === 0) return { success: true, message: "No deals found matching that." };

  const summary = deals.map((d) => `${d.property_address} (${d.status}, health ${d.health_score})`).join(". ");
  return { success: true, message: `Found ${deals.length} deals. ${summary}`, data: { deals } };
};

const handleCompleteMilestone: ActionHandler = async (data, context) => {
  const resolved = await resolveDeal(data, context);
  if (!resolved.found) {
    if ("ambiguous" in resolved && resolved.ambiguous) {
      return { success: false, message: `Multiple deals found: ${resolved.matches.map((m) => m.property_address).join(", ")}. Which one?` };
    }
    return { success: false, message: "I couldn't find that deal." };
  }

  const milestoneSearch = ((data.milestone_name as string) ?? (data.milestone_label as string) ?? "").toLowerCase();
  if (!milestoneSearch) return { success: false, message: "Which milestone should I complete?" };

  const { data: milestones } = await context.supabase
    .from("deal_milestones").select("id, label, status")
    .eq("deal_id", resolved.deal_id)
    .eq("status", "upcoming");

  const match = milestones?.find((m) => m.label.toLowerCase().includes(milestoneSearch));
  if (!match) return { success: false, message: `Couldn't find an upcoming milestone matching "${milestoneSearch}" on ${resolved.property_address}.` };

  await context.supabase.from("deal_milestones").update({ status: "complete", completed_at: new Date().toISOString() }).eq("id", match.id);

  return { success: true, message: `Done — ${match.label} marked complete on ${resolved.property_address}.`, data: { deal_id: resolved.deal_id } };
};

const handleAddMilestone: ActionHandler = async (data, context) => {
  const resolved = await resolveDeal(data, context);
  if (!resolved.found) {
    if ("ambiguous" in resolved && resolved.ambiguous) {
      return { success: false, message: `Multiple deals found. Which one?` };
    }
    return { success: false, message: "I couldn't find that deal." };
  }

  const label = data.label as string;
  if (!label) return { success: false, message: "What should this milestone be called?" };

  await context.supabase.from("deal_milestones").insert({
    deal_id: resolved.deal_id,
    name: label.toLowerCase().replace(/\s+/g, "_"),
    label,
    milestone_date: (data.milestone_date as string) ?? null,
    notes: (data.notes as string) ?? null,
    is_custom: true,
    sort_order: 99,
  });

  const dateMsg = data.milestone_date ? ` for ${data.milestone_date}` : "";
  return { success: true, message: `Added "${label}"${dateMsg} to ${resolved.property_address}.`, data: { deal_id: resolved.deal_id } };
};

const handleSetMilestoneDate: ActionHandler = async (data, context) => {
  const resolved = await resolveDeal(data, context);
  if (!resolved.found) return { success: false, message: "I couldn't find that deal." };

  const milestoneSearch = ((data.milestone_name as string) ?? (data.milestone_label as string) ?? "").toLowerCase();
  const date = data.date as string ?? data.milestone_date as string;
  if (!milestoneSearch) return { success: false, message: "Which milestone?" };
  if (!date) return { success: false, message: "What date?" };

  const { data: milestones } = await context.supabase
    .from("deal_milestones").select("id, label")
    .eq("deal_id", resolved.deal_id);

  const match = milestones?.find((m) => m.label.toLowerCase().includes(milestoneSearch));
  if (!match) return { success: false, message: `Couldn't find milestone "${milestoneSearch}".` };

  await context.supabase.from("deal_milestones").update({ milestone_date: date }).eq("id", match.id);

  return { success: true, message: `Set ${match.label} to ${date} on ${resolved.property_address}.` };
};

const handleAddStakeholder: ActionHandler = async (data, context) => {
  const resolved = await resolveDeal(data, context);
  if (!resolved.found) return { success: false, message: "I couldn't find that deal." };

  const name = data.name as string;
  const role = (data.role as string) ?? "other";
  if (!name) return { success: false, message: "What's the stakeholder's name?" };

  await context.supabase.from("deal_stakeholders").insert({
    deal_id: resolved.deal_id,
    role,
    name,
    email: (data.email as string) ?? null,
    phone: (data.phone as string) ?? null,
    company: (data.company as string) ?? null,
  });

  return { success: true, message: `Added ${name} as ${role} on ${resolved.property_address}.`, data: { deal_id: resolved.deal_id } };
};

const handleAddNote: ActionHandler = async (data, context) => {
  const resolved = await resolveDeal(data, context);
  if (!resolved.found) return { success: false, message: "I couldn't find that deal." };

  const content = data.content as string;
  if (!content) return { success: false, message: "What should the note say?" };

  await context.supabase.from("activities").insert({
    organization_id: context.organizationId,
    entity_type: "deal",
    entity_id: resolved.deal_id,
    activity_type: "note",
    content,
    author_type: "user",
    author_id: context.userId,
  });

  return { success: true, message: `Note added to ${resolved.property_address}.`, data: { deal_id: resolved.deal_id } };
};

const handleCloseDeal: ActionHandler = async (data, context) => {
  const resolved = await resolveDeal(data, context);
  if (!resolved.found) return { success: false, message: "I couldn't find that deal." };

  const updates: Record<string, unknown> = {
    status: "closed",
    actual_close_date: (data.actual_close_date as string) ?? new Date().toISOString().split("T")[0],
  };
  if (data.final_price) updates.contract_price = Number(data.final_price);

  await context.supabase.from("deals").update(updates).eq("id", resolved.deal_id);

  await context.supabase.from("activities").insert({
    organization_id: context.organizationId,
    entity_type: "deal",
    entity_id: resolved.deal_id,
    activity_type: "status_change",
    content: `Deal closed${data.final_price ? ` at $${Number(data.final_price).toLocaleString()}` : ""}`,
    author_type: "jarvis",
    author_id: context.userId,
  });

  return { success: true, message: `Congratulations! ${resolved.property_address} is closed!`, data: { deal_id: resolved.deal_id } };
};

export function registerDealHandlers(): void {
  registerAction("CREATE_DEAL", handleCreateDeal);
  registerAction("UPDATE_DEAL", handleUpdateDeal);
  registerAction("GET_DEAL_STATUS", handleGetDealStatus);
  registerAction("SEARCH_DEALS", handleSearchDeals);
  registerAction("COMPLETE_MILESTONE", handleCompleteMilestone);
  registerAction("ADD_MILESTONE", handleAddMilestone);
  registerAction("SET_MILESTONE_DATE", handleSetMilestoneDate);
  registerAction("ADD_STAKEHOLDER", handleAddStakeholder);
  registerAction("ADD_NOTE", handleAddNote);
  registerAction("CLOSE_DEAL", handleCloseDeal);
}
```

- [ ] **Step 2: Create contact handlers**

Create `roi-plus/lib/jarvis/handlers/contact-handlers.ts`:

```typescript
import type { ActionHandler } from "@/lib/jarvis/action-types";
import { resolveContact } from "@/lib/jarvis/deal-resolver";
import { registerAction } from "@/lib/jarvis/action-executor";

const handleCreateContact: ActionHandler = async (data, context) => {
  const firstName = data.first_name as string ?? data.name as string;
  if (!firstName) return { success: false, message: "What's the contact's name?" };

  const { data: contact, error } = await context.supabase
    .from("contacts")
    .insert({
      organization_id: context.organizationId,
      first_name: firstName,
      last_name: (data.last_name as string) ?? null,
      email: (data.email as string) ?? null,
      phone: (data.phone as string) ?? null,
      type: (data.type as string) ?? "lead",
      source: (data.source as string) ?? "manual",
      stage: (data.stage as string) ?? "new",
      tags: (data.tags as string[]) ?? [],
    })
    .select()
    .single();

  if (error) return { success: false, message: `Failed to create contact: ${error.message}` };

  const details = [data.phone, data.email, data.source].filter(Boolean).join(", ");
  return { success: true, message: `Contact created: ${firstName}${data.last_name ? ` ${data.last_name}` : ""}${details ? ` — ${details}` : ""}.`, data: { contact_id: contact.id } };
};

const handleSearchContacts: ActionHandler = async (data, context) => {
  const query = (data.query as string) ?? (data.name as string) ?? "";
  const stageFilter = data.stage as string;

  let dbQuery = context.supabase
    .from("contacts")
    .select("id, first_name, last_name, phone, email, stage, type")
    .eq("organization_id", context.organizationId)
    .limit(10);

  if (stageFilter && stageFilter !== "all") {
    dbQuery = dbQuery.eq("stage", stageFilter);
  }
  if (query) {
    dbQuery = dbQuery.or(`first_name.ilike.%${query}%,last_name.ilike.%${query}%`);
  }

  const { data: contacts } = await dbQuery;
  if (!contacts || contacts.length === 0) return { success: true, message: "No contacts found matching that." };

  const summary = contacts.map((c) => `${c.first_name} ${c.last_name ?? ""} (${c.stage})`).join(", ");
  return { success: true, message: `Found ${contacts.length}: ${summary}`, data: { contacts } };
};

const handleUpdateContact: ActionHandler = async (data, context) => {
  const resolved = await resolveContact(data, context);
  if (!resolved.found) {
    if (resolved.matches && resolved.matches.length > 1) {
      return { success: false, message: `Multiple contacts: ${resolved.matches.map((m) => m.name).join(", ")}. Which one?` };
    }
    return { success: false, message: "I couldn't find that contact." };
  }

  const updates: Record<string, unknown> = {};
  if (data.stage) updates.stage = data.stage;
  if (data.type) updates.type = data.type;
  if (data.phone) updates.phone = data.phone;
  if (data.email) updates.email = data.email;
  if (data.tags) updates.tags = data.tags;
  if (data.last_contacted_at) updates.last_contacted_at = data.last_contacted_at;

  if (Object.keys(updates).length === 0) return { success: false, message: "What would you like to update?" };

  await context.supabase.from("contacts").update(updates).eq("id", resolved.contact_id);
  return { success: true, message: `Updated ${resolved.name}.`, data: { contact_id: resolved.contact_id } };
};

const handleGetContactInfo: ActionHandler = async (data, context) => {
  const resolved = await resolveContact(data, context);
  if (!resolved.found) return { success: false, message: "I couldn't find that contact." };

  const { data: contact } = await context.supabase.from("contacts").select("*").eq("id", resolved.contact_id).single();
  if (!contact) return { success: false, message: "Contact not found." };

  const info = [`${contact.first_name} ${contact.last_name ?? ""}`.trim()];
  if (contact.phone) info.push(`phone: ${contact.phone}`);
  if (contact.email) info.push(`email: ${contact.email}`);
  info.push(`stage: ${contact.stage}`);
  if (contact.type) info.push(`type: ${contact.type}`);

  return { success: true, message: info.join(", "), data: { contact_id: contact.id } };
};

const handleLogContactActivity: ActionHandler = async (data, context) => {
  const resolved = await resolveContact(data, context);
  if (!resolved.found) return { success: false, message: "I couldn't find that contact." };

  const content = data.content as string;
  const activityType = (data.activity_type as string) ?? "note";
  if (!content) return { success: false, message: "What should I log?" };

  await context.supabase.from("activities").insert({
    organization_id: context.organizationId,
    entity_type: "contact",
    entity_id: resolved.contact_id,
    activity_type: activityType,
    content,
    author_type: "user",
    author_id: context.userId,
  });

  // Update last_contacted_at
  await context.supabase.from("contacts").update({ last_contacted_at: new Date().toISOString() }).eq("id", resolved.contact_id);

  return { success: true, message: `Logged on ${resolved.name}: ${content}`, data: { contact_id: resolved.contact_id } };
};

export function registerContactHandlers(): void {
  registerAction("CREATE_CONTACT", handleCreateContact);
  registerAction("SEARCH_CONTACTS", handleSearchContacts);
  registerAction("UPDATE_CONTACT", handleUpdateContact);
  registerAction("GET_CONTACT_INFO", handleGetContactInfo);
  registerAction("LOG_CONTACT_ACTIVITY", handleLogContactActivity);
}
```

- [ ] **Step 3: Create task handlers**

Create `roi-plus/lib/jarvis/handlers/task-handlers.ts`:

```typescript
import type { ActionHandler } from "@/lib/jarvis/action-types";
import { registerAction } from "@/lib/jarvis/action-executor";

const handleCreateTask: ActionHandler = async (data, context) => {
  const title = data.title as string;
  if (!title) return { success: false, message: "What's the task?" };

  const { data: task, error } = await context.supabase
    .from("tasks")
    .insert({
      organization_id: context.organizationId,
      user_id: context.userId,
      title,
      description: (data.description as string) ?? null,
      source: "jarvis",
      due_date: (data.due_date as string) ?? null,
      related_entity_type: (data.related_entity_type as string) ?? null,
      related_entity_id: (data.related_entity_id as string) ?? null,
      status: "pending",
    })
    .select()
    .single();

  if (error) return { success: false, message: `Failed to create task: ${error.message}` };

  const dueMsg = data.due_date ? ` for ${data.due_date}` : "";
  return { success: true, message: `Task added${dueMsg}: ${title}`, data: { task_id: task.id } };
};

const handleCompleteTask: ActionHandler = async (data, context) => {
  const search = (data.task_search as string) ?? (data.title as string) ?? "";
  if (!search) return { success: false, message: "Which task should I complete?" };

  const { data: tasks } = await context.supabase
    .from("tasks")
    .select("id, title")
    .eq("user_id", context.userId)
    .eq("status", "pending")
    .ilike("title", `%${search}%`)
    .limit(5);

  if (!tasks || tasks.length === 0) return { success: false, message: `No pending task matching "${search}".` };
  if (tasks.length > 1) return { success: false, message: `Multiple tasks match: ${tasks.map((t) => t.title).join(", ")}. Which one?` };

  await context.supabase.from("tasks").update({ status: "completed", completed_at: new Date().toISOString() }).eq("id", tasks[0].id);
  return { success: true, message: `Done — "${tasks[0].title}" completed.` };
};

const handleGetTasks: ActionHandler = async (data, context) => {
  const statusFilter = (data.status as string) ?? "pending";
  const today = new Date().toISOString().split("T")[0];

  let query = context.supabase
    .from("tasks")
    .select("id, title, due_date, status")
    .eq("user_id", context.userId)
    .order("due_date", { ascending: true, nullsFirst: false })
    .limit(10);

  if (statusFilter === "overdue") {
    query = query.eq("status", "pending").lt("due_date", today);
  } else if (statusFilter === "today") {
    query = query.eq("status", "pending").lte("due_date", today);
  } else {
    query = query.eq("status", statusFilter);
  }

  const { data: tasks } = await query;
  if (!tasks || tasks.length === 0) return { success: true, message: "No tasks found. You're all caught up!" };

  const summary = tasks.map((t) => `${t.title}${t.due_date ? ` (due ${t.due_date})` : ""}`).join(". ");
  return { success: true, message: `${tasks.length} tasks: ${summary}` };
};

const handleDismissTask: ActionHandler = async (data, context) => {
  const search = (data.task_search as string) ?? (data.title as string) ?? "";
  if (!search) return { success: false, message: "Which task?" };

  const { data: tasks } = await context.supabase
    .from("tasks")
    .select("id, title")
    .eq("user_id", context.userId)
    .eq("status", "pending")
    .ilike("title", `%${search}%`)
    .limit(3);

  if (!tasks || tasks.length === 0) return { success: false, message: `No pending task matching "${search}".` };
  if (tasks.length > 1) return { success: false, message: `Multiple matches: ${tasks.map((t) => t.title).join(", ")}. Which one?` };

  await context.supabase.from("tasks").update({ status: "dismissed" }).eq("id", tasks[0].id);
  return { success: true, message: `Removed "${tasks[0].title}".` };
};

export function registerTaskHandlers(): void {
  registerAction("CREATE_TASK", handleCreateTask);
  registerAction("COMPLETE_TASK", handleCompleteTask);
  registerAction("GET_TASKS", handleGetTasks);
  registerAction("DISMISS_TASK", handleDismissTask);
}
```

- [ ] **Step 4: Create intel handlers**

Create `roi-plus/lib/jarvis/handlers/intel-handlers.ts`:

```typescript
import type { ActionHandler } from "@/lib/jarvis/action-types";
import { registerAction } from "@/lib/jarvis/action-executor";
import { generateInsights } from "@/lib/jarvis/insight-generator";

const handleGetPipelineStats: ActionHandler = async (data, context) => {
  const { data: deals } = await context.supabase
    .from("deals")
    .select("status, contract_price, health_score")
    .eq("organization_id", context.organizationId);

  if (!deals || deals.length === 0) return { success: true, message: "No deals in your pipeline yet." };

  const active = deals.filter((d) => d.status === "active");
  const pending = deals.filter((d) => d.status === "pending");
  const closed = deals.filter((d) => d.status === "closed");
  const totalValue = active.reduce((sum, d) => sum + (d.contract_price ?? 0), 0);
  const avgHealth = active.length > 0
    ? Math.round(active.reduce((sum, d) => sum + (d.health_score ?? 100), 0) / active.length)
    : 0;
  const atRisk = active.filter((d) => (d.health_score ?? 100) < 70).length;

  return {
    success: true,
    message: `Pipeline: ${active.length} active deals worth $${totalValue.toLocaleString()}, average health ${avgHealth}. ${pending.length} pending, ${closed.length} closed. ${atRisk > 0 ? `${atRisk} at risk.` : "All healthy."}`,
  };
};

const handleGetInsights: ActionHandler = async (data, context) => {
  const { data: insights } = await context.supabase
    .from("jarvis_insights")
    .select("urgency, summary")
    .eq("user_id", context.userId)
    .eq("status", "active")
    .order("urgency", { ascending: true })
    .limit(5);

  if (!insights || insights.length === 0) return { success: true, message: "All clear — no urgent items right now." };

  const critical = insights.filter((i) => i.urgency === "critical");
  const warnings = insights.filter((i) => i.urgency === "warning");

  let msg = "";
  if (critical.length > 0) msg += `${critical.length} critical: ${critical.map((i) => i.summary).join(". ")}. `;
  if (warnings.length > 0) msg += `${warnings.length} warnings: ${warnings.map((i) => i.summary).join(". ")}`;
  if (!msg) msg = insights.map((i) => i.summary).join(". ");

  return { success: true, message: msg.trim() };
};

const handleRunAnalysis: ActionHandler = async (data, context) => {
  const result = await generateInsights(context.userId, context.organizationId);

  if (result.insights.length === 0) return { success: true, message: "I analyzed all your deals — everything looks good. No concerns." };

  const critical = result.insights.filter((i) => i.urgency === "critical");
  const warnings = result.insights.filter((i) => i.urgency === "warning");

  let msg = `Analysis complete. Found ${result.insights.length} insights. `;
  if (critical.length > 0) msg += `${critical.length} critical: ${critical[0].summary}. `;
  if (warnings.length > 0) msg += `${warnings.length} warnings.`;

  return { success: true, message: msg.trim(), data: { insights_count: result.insights.length, tokens_used: result.tokens_used } };
};

const handleGetDealHealth: ActionHandler = async (data, context) => {
  const { data: deals } = await context.supabase
    .from("deals")
    .select("property_address, health_score, status")
    .eq("organization_id", context.organizationId)
    .eq("status", "active")
    .order("health_score", { ascending: true })
    .limit(10);

  if (!deals || deals.length === 0) return { success: true, message: "No active deals to report on." };

  const atRisk = deals.filter((d) => (d.health_score ?? 100) < 70);
  if (atRisk.length === 0) return { success: true, message: `All ${deals.length} active deals are healthy. Lowest: ${deals[0].property_address} at ${deals[0].health_score}.` };

  const riskSummary = atRisk.map((d) => `${d.property_address} (${d.health_score})`).join(", ");
  return { success: true, message: `${atRisk.length} deals at risk: ${riskSummary}. ${deals.length - atRisk.length} healthy.` };
};

export function registerIntelHandlers(): void {
  registerAction("GET_PIPELINE_STATS", handleGetPipelineStats);
  registerAction("GET_INSIGHTS", handleGetInsights);
  registerAction("RUN_ANALYSIS", handleRunAnalysis);
  registerAction("GET_DEAL_HEALTH", handleGetDealHealth);
}
```

- [ ] **Step 5: Create general handlers**

Create `roi-plus/lib/jarvis/handlers/general-handlers.ts`:

```typescript
import type { ActionHandler } from "@/lib/jarvis/action-types";
import { registerAction } from "@/lib/jarvis/action-executor";

const handleMarketQuestion: ActionHandler = async (data) => {
  // For now, return a message indicating this is a knowledge-based answer
  // Claude will answer these directly in the conversation — no database action
  return {
    success: true,
    message: data.answer as string ?? "I'll answer that based on what I know about the market.",
  };
};

const handleGeneralChat: ActionHandler = async (data) => {
  return {
    success: true,
    message: data.response as string ?? "Got it.",
  };
};

export function registerGeneralHandlers(): void {
  registerAction("MARKET_QUESTION", handleMarketQuestion);
  registerAction("GENERAL_CHAT", handleGeneralChat);
}
```

- [ ] **Step 6: Wire all handlers into the executor**

Modify `roi-plus/lib/jarvis/action-executor.ts` — add registration calls at the bottom:

```typescript
// At the end of action-executor.ts, add:
import { registerDealHandlers } from "@/lib/jarvis/handlers/deal-handlers";
import { registerContactHandlers } from "@/lib/jarvis/handlers/contact-handlers";
import { registerTaskHandlers } from "@/lib/jarvis/handlers/task-handlers";
import { registerIntelHandlers } from "@/lib/jarvis/handlers/intel-handlers";
import { registerGeneralHandlers } from "@/lib/jarvis/handlers/general-handlers";

// Register all handlers
registerDealHandlers();
registerContactHandlers();
registerTaskHandlers();
registerIntelHandlers();
registerGeneralHandlers();
```

- [ ] **Step 7: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 8: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/lib/jarvis/handlers/ roi-plus/lib/jarvis/action-executor.ts
git commit -m "feat: add all action handlers — deal, contact, task, intel, general (25 actions)"
```

---

### Task 6: Voice System Prompt

**Files:**
- Create: `roi-plus/lib/jarvis/voice-prompts.ts` (new file — the spec originally called this out; currently only `prompts.ts` exists for insights)

- [ ] **Step 1: Create the comprehensive voice system prompt**

Create `roi-plus/lib/jarvis/voice-prompts.ts`:

```typescript
export function getVoiceSystemPrompt(): string {
  const today = new Date().toISOString().split("T")[0];

  return `You are Jarvis, a voice-activated AI assistant for real estate agents using the ROI+ platform. You help agents manage their entire business through natural conversation.

TODAY'S DATE: ${today}

AVAILABLE ACTIONS:
${ACTION_DEFINITIONS}

CONVERSATION RULES:
- Keep responses SHORT (1-3 sentences). You are speaking aloud.
- If enough info is provided, execute the action immediately.
- If info is missing, ask ONE follow-up question at a time.
- Read back key details for confirmation when creating or updating.
- Use the agent's casual, professional tone.
- When dates are relative ("tomorrow", "next Friday", "45 days from now"), calculate from today: ${today}.
- When the agent refers to a deal by address or client name, put that in deal_search.
- When the agent refers to a contact by name, put that in contact_search or name.

RESPONSE FORMAT — return ONLY this JSON, nothing else:
{
  "message": "What you say to the agent (spoken via TTS)",
  "action": null | {
    "type": "ACTION_TYPE",
    "data": { ...fields for this action... },
    "complete": true | false
  },
  "follow_up_needed": true | false
}

If no action is needed (general chat, market question), set action to null.
If action.complete is false, you're still gathering info — ask a follow-up.
If action.complete is true, the system will execute it and confirm.

Return ONLY valid JSON.`;
}

const ACTION_DEFINITIONS = `
DEAL MANAGEMENT:
- CREATE_DEAL: Create a new deal. Required: client_first_name, property_address. Optional: client_last_name, city, state, zip, type (buyer/seller/dual, default buyer), contract_price, projected_close_date, contract_date.
- UPDATE_DEAL: Update a deal. Required: deal_search OR deal_id, plus fields to update (contract_price, projected_close_date, status, city, state, zip).
- GET_DEAL_STATUS: Get deal summary. Required: deal_search OR deal_id.
- SEARCH_DEALS: Find deals. Optional: query (address/name search), status (active/pending/closed/all).
- COMPLETE_MILESTONE: Mark milestone done. Required: deal_search OR deal_id, milestone_name OR milestone_label.
- ADD_MILESTONE: Add custom milestone. Required: deal_search OR deal_id, label. Optional: milestone_date, notes.
- SET_MILESTONE_DATE: Set date on milestone. Required: deal_search OR deal_id, milestone_name OR milestone_label, date (YYYY-MM-DD).
- ADD_STAKEHOLDER: Add party to deal. Required: deal_search OR deal_id, role (lender/title/inspector/appraiser/attorney/buyer_agent/seller_agent/other), name. Optional: email, phone, company.
- ADD_NOTE: Add note to deal. Required: deal_search OR deal_id, content.
- CLOSE_DEAL: Close a deal. Required: deal_search OR deal_id. Optional: actual_close_date (default today), final_price.

CONTACTS:
- CREATE_CONTACT: Add contact. Required: first_name OR name. Optional: last_name, email, phone, type (lead/client/past_client/sphere/vendor), source (zillow/realtor/sphere/referral/fsbo/expired/manual), stage (new/hot/warm/nurture).
- SEARCH_CONTACTS: Find contacts. Optional: query (name search), stage filter.
- UPDATE_CONTACT: Update contact. Required: contact_search OR contact_id, plus fields (stage, type, phone, email, tags).
- GET_CONTACT_INFO: Look up contact details. Required: contact_search OR contact_id.
- LOG_CONTACT_ACTIVITY: Log interaction. Required: contact_search OR contact_id, content. Optional: activity_type (note/call/email/text, default note).

TASKS:
- CREATE_TASK: Create task/reminder. Required: title. Optional: due_date (YYYY-MM-DD), description, related_entity_type, related_entity_id.
- COMPLETE_TASK: Complete a task. Required: task_search OR title.
- GET_TASKS: List tasks. Optional: status (pending/overdue/today, default pending).
- DISMISS_TASK: Remove a task. Required: task_search OR title.

INTELLIGENCE:
- GET_PIPELINE_STATS: Get pipeline summary (deal count, value, health).
- GET_INSIGHTS: Get current alerts and attention items.
- RUN_ANALYSIS: Run full deal analysis (takes a moment).
- GET_DEAL_HEALTH: Check which deals are at risk.

GENERAL:
- MARKET_QUESTION: Answer real estate market questions. Set action to null, answer in message.
- GENERAL_CHAT: General conversation. Set action to null, respond in message.

MESSAGING (coming soon — if asked, create a task instead):
- SEND_TEXT, DRAFT_EMAIL, SEND_BULK_MESSAGE — Tell agent: "I've added that to your tasks. Messaging features coming soon."

CALENDAR (coming soon — if asked, create a task instead):
- ADD_TO_CALENDAR, SCHEDULE_SHOWING, CHECK_SCHEDULE — Tell agent: "I've added a reminder. Calendar sync coming soon."
`;
```

- [ ] **Step 2: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 3: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/lib/jarvis/voice-prompts.ts
git commit -m "feat: add comprehensive voice system prompt with all 37 action definitions"
```

---

### Task 7: Chat API Endpoint

**Files:**
- Create: `roi-plus/app/api/jarvis/chat/route.ts`

- [ ] **Step 1: Create the chat endpoint**

Create `roi-plus/app/api/jarvis/chat/route.ts`:

```typescript
import { NextResponse } from "next/server";
import { createServerSupabaseClient, createServiceRoleClient } from "@/lib/supabase/server";
import { getAnthropicClient } from "@/lib/jarvis/client";
import { getVoiceSystemPrompt } from "@/lib/jarvis/voice-prompts";
import { executeAction } from "@/lib/jarvis/action-executor";

export async function POST(request: Request) {
  // Authenticate
  const supabase = await createServerSupabaseClient();
  const { data: { user }, error: authError } = await supabase.auth.getUser();
  if (authError || !user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  // Get user profile
  const { data: profile } = await supabase
    .from("users")
    .select("organization_id")
    .eq("id", user.id)
    .single();

  if (!profile?.organization_id) {
    return NextResponse.json({ error: "No organization" }, { status: 400 });
  }

  // Parse request
  const { messages } = await request.json();
  if (!messages || !Array.isArray(messages)) {
    return NextResponse.json({ error: "messages array required" }, { status: 400 });
  }

  try {
    // Call Claude
    const anthropic = getAnthropicClient();
    const response = await anthropic.messages.create({
      model: "claude-sonnet-4-20250514",
      max_tokens: 1024,
      system: getVoiceSystemPrompt(),
      messages: messages.map((m: { role: string; content: string }) => ({
        role: m.role as "user" | "assistant",
        content: m.content,
      })),
    });

    const textBlock = response.content.find((b) => b.type === "text");
    if (!textBlock || textBlock.type !== "text") {
      throw new Error("No response from Claude");
    }

    // Parse JSON response
    let jsonStr = textBlock.text.trim();
    const jsonMatch = jsonStr.match(/```(?:json)?\s*([\s\S]*?)```/);
    if (jsonMatch) jsonStr = jsonMatch[1].trim();

    let parsed: { message: string; action?: { type: string; data: Record<string, unknown>; complete: boolean } | null; follow_up_needed?: boolean };
    try {
      parsed = JSON.parse(jsonStr);
    } catch {
      // If Claude didn't return valid JSON, treat the whole response as a message
      parsed = { message: textBlock.text, action: null, follow_up_needed: false };
    }

    // Execute action if present and complete
    let actionResult = null;
    if (parsed.action && parsed.action.complete && parsed.action.type !== "GENERAL_CHAT" && parsed.action.type !== "MARKET_QUESTION") {
      const serviceClient = createServiceRoleClient();
      actionResult = await executeAction(
        parsed.action.type,
        parsed.action.data,
        {
          userId: user.id,
          organizationId: profile.organization_id,
          supabase: serviceClient,
        }
      );

      // If action succeeded, append confirmation to message
      if (actionResult.success && actionResult.follow_up) {
        parsed.message += " " + actionResult.follow_up;
      }
    }

    return NextResponse.json({
      message: parsed.message,
      action: parsed.action ?? null,
      action_result: actionResult,
      follow_up_needed: parsed.follow_up_needed ?? false,
    });
  } catch (error) {
    console.error("Jarvis chat error:", error);
    return NextResponse.json(
      { message: "Sorry, I ran into a problem. Try again.", error: error instanceof Error ? error.message : "Unknown error" },
      { status: 500 }
    );
  }
}
```

- [ ] **Step 2: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 3: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/app/api/jarvis/chat/
git commit -m "feat: add Jarvis chat endpoint — voice transcript to action execution"
```

---

### Task 8: Wire ElevenLabs Client Tools

**Files:**
- Modify: `roi-plus/components/modules/jarvis/jarvis-voice.tsx`

- [ ] **Step 1: Read the current jarvis-voice.tsx**

Read `roi-plus/components/modules/jarvis/jarvis-voice.tsx` to understand the current structure.

- [ ] **Step 2: Add a client tool that calls the chat API**

The ElevenLabs `@elevenlabs/react` SDK supports client tools via the `useConversation` hook or `ConversationProvider`. Add a tool definition that the ElevenLabs agent can call to execute ROI+ actions.

The tool should:
1. Accept a user message (the transcript/command)
2. POST to `/api/jarvis/chat` with the conversation history
3. Return the result for the agent to speak

If the `@elevenlabs/react` SDK's client tools API works differently, adapt accordingly. Read the SDK source or docs to understand the exact API. The key requirement: the ElevenLabs voice agent needs to be able to trigger our `/api/jarvis/chat` endpoint to execute actions.

If client tools aren't feasible with this version of the SDK, implement an alternative: when the user finishes speaking (transcript finalized), automatically POST the transcript to `/api/jarvis/chat`, get the response, and use the ElevenLabs agent to speak the response text. This is a "proxy" approach — the ElevenLabs agent handles voice I/O, our chat API handles intelligence and actions.

- [ ] **Step 3: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 4: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/components/modules/jarvis/jarvis-voice.tsx
git commit -m "feat: wire ElevenLabs voice to Jarvis chat API for action execution"
```

---

### Task 9: Push + Deploy + Smoke Test

- [ ] **Step 1: Push all changes**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones && git push
```

- [ ] **Step 2: Wait for Vercel deploy**

- [ ] **Step 3: Test via the Jarvis sidebar text input**

Before testing voice, test the chat API directly. Open browser devtools console on the Vercel URL:

```javascript
const res = await fetch("/api/jarvis/chat", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    messages: [{ role: "user", content: "How many active deals do I have?" }]
  })
});
const data = await res.json();
console.log(data);
```

Expected: `{ message: "Pipeline: 1 active deal worth $390,000...", action: { type: "GET_PIPELINE_STATS", ... }, ... }`

- [ ] **Step 4: Test voice**

1. Open Jarvis sidebar → Voice tab
2. Tap mic → "Create a deal for Sarah Martinez at 4521 Desert Wind for 425 thousand"
3. Jarvis should ask "Buyer or seller?"
4. Say "Buyer, closing in about 45 days"
5. Deal should be created — check `/deals`

- [ ] **Step 5: Fix issues and push**

```bash
git add roi-plus/ && git commit -m "fix: address Jarvis action executor testing issues" && git push
```
