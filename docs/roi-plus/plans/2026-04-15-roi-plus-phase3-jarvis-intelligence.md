# ROI+ Phase 3: Jarvis Intelligence — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build Jarvis as a proactive intelligence layer — deal risk detection, milestone reminders, morning briefings, contextual sidebar, and quick actions. The agent opens the app and Jarvis tells them what needs attention without asking.

**Architecture:** Claude API (Anthropic SDK) for insight generation. Supabase Edge Function for scheduled analysis runs. Insights stored in `jarvis_insights` table, consumed by the sidebar and Command Center. Real-time updates via Supabase Realtime subscriptions.

**Tech Stack:** @anthropic-ai/sdk (Claude API), Supabase Edge Functions (Deno), Supabase Realtime, existing Next.js 16 + TanStack Query stack.

**Builds on:** Phase 1 (foundation) + Phase 2 (deals, milestones, stakeholders, activities). The `jarvis_insights` table already exists in the database. The Jarvis sidebar shell exists but shows a placeholder.

---

## File Structure (Phase 3 additions)

```
roi-plus/
├── app/
│   ├── (dashboard)/
│   │   ├── layout.tsx              # Modified — pass deal context to Jarvis sidebar
│   │   └── page.tsx                # Modified — add Jarvis briefing bar (partial, full in Phase 5)
│   └── api/
│       └── jarvis/
│           ├── generate/route.ts   # POST — trigger insight generation for current user
│           └── dismiss/route.ts    # POST — dismiss an insight
├── components/
│   ├── layout/
│   │   └── jarvis-sidebar.tsx      # Modified — real insights, quick actions, context awareness
│   └── modules/
│       └── jarvis/
│           ├── insight-card.tsx     # Single insight display with actions
│           ├── briefing-bar.tsx     # Top-of-page Jarvis alert banner
│           └── quick-action.tsx     # One-click action button
├── lib/
│   └── jarvis/
│       ├── client.ts               # Anthropic SDK client wrapper
│       ├── prompts.ts              # System prompts for insight generation
│       ├── context-builder.ts      # Assembles deal/contact context for Claude
│       ├── insight-generator.ts    # Core logic: analyze deals → produce insights
│       └── types.ts                # Jarvis-specific TypeScript types
├── hooks/
│   ├── use-insights.ts             # TanStack Query hooks for insights
│   └── use-realtime-insights.ts    # Supabase Realtime subscription for live updates
└── types/
    └── database.ts                 # Modified — full jarvis_insights types (replace stub)
```

---

### Task 1: Install Anthropic SDK + Update Types

**Files:**
- Install: `@anthropic-ai/sdk`
- Modify: `roi-plus/types/database.ts` — replace jarvis_insights stub with full types

- [ ] **Step 1: Install the Anthropic SDK**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones/roi-plus
npm install @anthropic-ai/sdk
```

- [ ] **Step 2: Update .env.local with Anthropic API key**

Read `roi-plus/.env.local`. Replace `ANTHROPIC_API_KEY=your-anthropic-key-here` with a real key. If the user hasn't provided one yet, leave as placeholder and flag it.

Also update `.env.local.example` to document it.

- [ ] **Step 3: Replace jarvis_insights stub in database.ts**

Read `roi-plus/types/database.ts`. Find the jarvis_insights stub:
```typescript
jarvis_insights: { Row: Record<string, unknown>; ... };
```

Replace with full types matching the migration schema:

```typescript
jarvis_insights: {
  Relationships: [];
  Row: {
    id: string;
    organization_id: string;
    user_id: string;
    entity_type: string | null;
    entity_id: string | null;
    urgency: "critical" | "warning" | "info";
    summary: string;
    detail: string | null;
    suggested_action: Json | null;
    status: "active" | "dismissed" | "acted_on";
    expires_at: string | null;
    created_at: string;
  };
  Insert: {
    id?: string;
    organization_id: string;
    user_id: string;
    entity_type?: string | null;
    entity_id?: string | null;
    urgency?: "critical" | "warning" | "info";
    summary: string;
    detail?: string | null;
    suggested_action?: Json | null;
    status?: "active" | "dismissed" | "acted_on";
    expires_at?: string | null;
    created_at?: string;
  };
  Update: {
    organization_id?: string;
    user_id?: string;
    entity_type?: string | null;
    entity_id?: string | null;
    urgency?: "critical" | "warning" | "info";
    summary?: string;
    detail?: string | null;
    suggested_action?: Json | null;
    status?: "active" | "dismissed" | "acted_on";
    expires_at?: string | null;
  };
};
```

- [ ] **Step 4: Verify build**

```bash
npm run build
```

- [ ] **Step 5: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/
git commit -m "feat: install Anthropic SDK and add full jarvis_insights types"
```

---

### Task 2: Jarvis Types + Claude Client + Prompts

**Files:**
- Create: `roi-plus/lib/jarvis/types.ts`
- Create: `roi-plus/lib/jarvis/client.ts`
- Create: `roi-plus/lib/jarvis/prompts.ts`

- [ ] **Step 1: Create Jarvis types**

Create `roi-plus/lib/jarvis/types.ts`:

```typescript
export interface JarvisInsight {
  urgency: "critical" | "warning" | "info";
  summary: string;
  detail: string;
  entity_type?: "deal" | "contact";
  entity_id?: string;
  suggested_action?: SuggestedAction;
  expires_in_hours?: number;
}

export interface SuggestedAction {
  type: "navigate" | "complete_milestone" | "add_note" | "send_message" | "create_task";
  label: string;
  payload: Record<string, string>;
}

export interface DealContext {
  id: string;
  property_address: string;
  client_name: string;
  type: string;
  status: string;
  health_score: number;
  contract_price: number | null;
  projected_close_date: string | null;
  days_to_close: number | null;
  milestones: {
    label: string;
    status: string;
    milestone_date: string | null;
    days_until: number | null;
  }[];
  stakeholders: {
    role: string;
    name: string;
    last_activity_days_ago: number | null;
  }[];
  recent_activities: {
    type: string;
    content: string | null;
    created_at: string;
  }[];
}

export interface InsightGenerationResult {
  insights: JarvisInsight[];
  model_used: string;
  tokens_used: number;
}
```

- [ ] **Step 2: Create the Claude API client wrapper**

Create `roi-plus/lib/jarvis/client.ts`:

```typescript
import Anthropic from "@anthropic-ai/sdk";

let client: Anthropic | null = null;

export function getAnthropicClient(): Anthropic {
  if (!client) {
    const apiKey = process.env.ANTHROPIC_API_KEY;
    if (!apiKey || apiKey === "your-anthropic-key-here") {
      throw new Error("ANTHROPIC_API_KEY is not configured. Set it in .env.local.");
    }
    client = new Anthropic({ apiKey });
  }
  return client;
}

export async function generateStructuredResponse<T>(
  systemPrompt: string,
  userMessage: string,
  options?: { model?: string; maxTokens?: number }
): Promise<{ result: T; tokensUsed: number }> {
  const anthropic = getAnthropicClient();
  const model = options?.model ?? "claude-sonnet-4-20250514";
  const maxTokens = options?.maxTokens ?? 2048;

  const response = await anthropic.messages.create({
    model,
    max_tokens: maxTokens,
    system: systemPrompt,
    messages: [{ role: "user", content: userMessage }],
  });

  const textBlock = response.content.find((block) => block.type === "text");
  if (!textBlock || textBlock.type !== "text") {
    throw new Error("No text response from Claude");
  }

  // Extract JSON from the response (handle markdown code blocks)
  let jsonStr = textBlock.text.trim();
  const jsonMatch = jsonStr.match(/```(?:json)?\s*([\s\S]*?)```/);
  if (jsonMatch) {
    jsonStr = jsonMatch[1].trim();
  }

  const result = JSON.parse(jsonStr) as T;
  const tokensUsed = (response.usage?.input_tokens ?? 0) + (response.usage?.output_tokens ?? 0);

  return { result, tokensUsed };
}
```

- [ ] **Step 3: Create the system prompts**

Create `roi-plus/lib/jarvis/prompts.ts`:

```typescript
export const DEAL_ANALYSIS_SYSTEM_PROMPT = `You are Jarvis, an AI assistant for real estate agents using the ROI+ platform. Your job is to analyze active deals and generate proactive insights that help agents stay on top of their transactions.

You will receive a JSON array of active deals with their milestones, stakeholders, and recent activity. Analyze each deal and produce actionable insights.

RULES:
- Focus on urgency: what needs attention RIGHT NOW vs. what can wait
- Be specific: mention property addresses, client names, and exact dates
- Be concise: each insight summary should be one sentence (under 120 chars)
- Suggest concrete actions the agent can take
- Flag risks early: silent lenders, approaching deadlines, overdue milestones

INSIGHT URGENCY LEVELS:
- "critical": Action needed today. Overdue milestones, deadlines within 24 hours, stakeholder crises.
- "warning": Action needed this week. Approaching deadlines (2-5 days), silent stakeholders (5+ days no activity), health score drops.
- "info": Good to know. Positive updates, upcoming milestones (5+ days out), deal health improvements.

RESPONSE FORMAT:
Return a JSON array of insight objects. Each insight must have:
{
  "urgency": "critical" | "warning" | "info",
  "summary": "One-sentence summary under 120 chars",
  "detail": "2-3 sentence explanation with specific recommendations",
  "entity_type": "deal",
  "entity_id": "uuid of the deal",
  "suggested_action": {
    "type": "navigate" | "complete_milestone" | "add_note" | "create_task",
    "label": "Button label for the action",
    "payload": { "key": "value" }
  },
  "expires_in_hours": 24
}

Return between 0 and 10 insights. If everything looks good, return an empty array. Quality over quantity — only flag what truly matters.

NEVER invent data. Only use information provided in the deal context.
Return ONLY valid JSON — no markdown, no explanation, just the JSON array.`;

export const MILESTONE_REMINDER_PROMPT = `You are Jarvis, helping a real estate agent stay on top of deal milestones.

Given a list of upcoming milestones (within the next 7 days), generate a brief, encouraging reminder for each one. The tone should be:
- Professional but friendly
- Action-oriented ("Call the appraiser" not "The appraisal is upcoming")
- Specific to the milestone type (you understand real estate transactions)

For each milestone, return:
{
  "urgency": "critical" if due today/tomorrow, "warning" if 2-5 days, "info" if 5-7 days,
  "summary": "One-sentence reminder under 120 chars",
  "detail": "What specifically to do and why it matters",
  "entity_type": "deal",
  "entity_id": "deal uuid",
  "suggested_action": { "type": "navigate", "label": "View Deal", "payload": { "url": "/deals/{deal_id}" } },
  "expires_in_hours": hours until the milestone date
}

Return ONLY valid JSON array.`;
```

- [ ] **Step 4: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 5: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/lib/jarvis/
git commit -m "feat: add Jarvis types, Claude API client wrapper, and system prompts"
```

---

### Task 3: Context Builder + Insight Generator

**Files:**
- Create: `roi-plus/lib/jarvis/context-builder.ts`
- Create: `roi-plus/lib/jarvis/insight-generator.ts`

- [ ] **Step 1: Create the context builder**

Create `roi-plus/lib/jarvis/context-builder.ts`:

```typescript
import { createServiceRoleClient } from "@/lib/supabase/server";
import type { DealContext } from "@/lib/jarvis/types";

export async function buildDealContexts(organizationId: string): Promise<DealContext[]> {
  const supabase = createServiceRoleClient();
  const now = new Date();

  // Fetch all active deals for this organization
  const { data: deals, error: dealsError } = await supabase
    .from("deals")
    .select("*")
    .eq("organization_id", organizationId)
    .in("status", ["active", "pending"])
    .order("health_score", { ascending: true });

  if (dealsError || !deals) return [];

  const contexts: DealContext[] = [];

  for (const deal of deals) {
    // Fetch client name
    let clientName = "Unknown Client";
    if (deal.client_contact_id) {
      const { data: contact } = await supabase
        .from("contacts")
        .select("first_name, last_name")
        .eq("id", deal.client_contact_id)
        .single();
      if (contact) {
        clientName = `${contact.first_name} ${contact.last_name ?? ""}`.trim();
      }
    }

    // Fetch milestones
    const { data: milestones } = await supabase
      .from("deal_milestones")
      .select("label, status, milestone_date")
      .eq("deal_id", deal.id)
      .order("sort_order", { ascending: true });

    // Fetch stakeholders
    const { data: stakeholders } = await supabase
      .from("deal_stakeholders")
      .select("role, name, last_activity_at")
      .eq("deal_id", deal.id);

    // Fetch recent activities (last 10)
    const { data: activities } = await supabase
      .from("activities")
      .select("activity_type, content, created_at")
      .eq("entity_type", "deal")
      .eq("entity_id", deal.id)
      .order("created_at", { ascending: false })
      .limit(10);

    // Calculate days to close
    let daysToClose: number | null = null;
    if (deal.projected_close_date) {
      const closeDate = new Date(deal.projected_close_date);
      daysToClose = Math.ceil((closeDate.getTime() - now.getTime()) / (1000 * 60 * 60 * 24));
    }

    contexts.push({
      id: deal.id,
      property_address: deal.property_address,
      client_name: clientName,
      type: deal.type,
      status: deal.status,
      health_score: deal.health_score ?? 100,
      contract_price: deal.contract_price,
      projected_close_date: deal.projected_close_date,
      days_to_close: daysToClose,
      milestones: (milestones ?? []).map((m) => ({
        label: m.label,
        status: m.status,
        milestone_date: m.milestone_date,
        days_until: m.milestone_date
          ? Math.ceil((new Date(m.milestone_date).getTime() - now.getTime()) / (1000 * 60 * 60 * 24))
          : null,
      })),
      stakeholders: (stakeholders ?? []).map((s) => ({
        role: s.role,
        name: s.name,
        last_activity_days_ago: s.last_activity_at
          ? Math.floor((now.getTime() - new Date(s.last_activity_at).getTime()) / (1000 * 60 * 60 * 24))
          : null,
      })),
      recent_activities: (activities ?? []).map((a) => ({
        type: a.activity_type,
        content: a.content,
        created_at: a.created_at,
      })),
    });
  }

  return contexts;
}
```

- [ ] **Step 2: Create the insight generator**

Create `roi-plus/lib/jarvis/insight-generator.ts`:

```typescript
import { generateStructuredResponse } from "@/lib/jarvis/client";
import { DEAL_ANALYSIS_SYSTEM_PROMPT } from "@/lib/jarvis/prompts";
import { buildDealContexts } from "@/lib/jarvis/context-builder";
import { createServiceRoleClient } from "@/lib/supabase/server";
import type { JarvisInsight, InsightGenerationResult } from "@/lib/jarvis/types";

export async function generateInsights(
  userId: string,
  organizationId: string
): Promise<InsightGenerationResult> {
  const contexts = await buildDealContexts(organizationId);

  if (contexts.length === 0) {
    return { insights: [], model_used: "none", tokens_used: 0 };
  }

  // Also check for milestones due in the next 7 days across all deals
  const upcomingMilestones = contexts.flatMap((deal) =>
    deal.milestones
      .filter((m) => m.status === "upcoming" && m.days_until !== null && m.days_until >= 0 && m.days_until <= 7)
      .map((m) => ({ ...m, deal_address: deal.property_address, deal_id: deal.id }))
  );

  const userMessage = JSON.stringify({
    deals: contexts,
    upcoming_milestones_7_days: upcomingMilestones,
    current_date: new Date().toISOString().split("T")[0],
  });

  try {
    const { result: insights, tokensUsed } = await generateStructuredResponse<JarvisInsight[]>(
      DEAL_ANALYSIS_SYSTEM_PROMPT,
      userMessage,
      { model: "claude-sonnet-4-20250514", maxTokens: 2048 }
    );

    // Save insights to database
    await saveInsights(userId, organizationId, insights);

    return {
      insights,
      model_used: "claude-sonnet-4-20250514",
      tokens_used: tokensUsed,
    };
  } catch (error) {
    console.error("Jarvis insight generation failed:", error);
    return { insights: [], model_used: "error", tokens_used: 0 };
  }
}

async function saveInsights(
  userId: string,
  organizationId: string,
  insights: JarvisInsight[]
): Promise<void> {
  if (insights.length === 0) return;

  const supabase = createServiceRoleClient();

  // Expire old active insights for this user
  await supabase
    .from("jarvis_insights")
    .update({ status: "dismissed" })
    .eq("user_id", userId)
    .eq("status", "active");

  // Insert new insights
  const rows = insights.map((insight) => ({
    organization_id: organizationId,
    user_id: userId,
    entity_type: insight.entity_type ?? null,
    entity_id: insight.entity_id ?? null,
    urgency: insight.urgency,
    summary: insight.summary,
    detail: insight.detail,
    suggested_action: insight.suggested_action as unknown as Record<string, unknown> ?? null,
    status: "active" as const,
    expires_at: insight.expires_in_hours
      ? new Date(Date.now() + insight.expires_in_hours * 60 * 60 * 1000).toISOString()
      : null,
  }));

  const { error } = await supabase.from("jarvis_insights").insert(rows);
  if (error) {
    console.error("Failed to save Jarvis insights:", error);
  }
}
```

- [ ] **Step 3: Verify build**

```bash
cd roi-plus && npm run build
```

Note: These are server-only files (they use `createServiceRoleClient`). They'll only run in API routes or server components, not client-side.

- [ ] **Step 4: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/lib/jarvis/
git commit -m "feat: add Jarvis context builder and insight generator with Claude API"
```

---

### Task 4: Jarvis API Routes

**Files:**
- Create: `roi-plus/app/api/jarvis/generate/route.ts`
- Create: `roi-plus/app/api/jarvis/dismiss/route.ts`

- [ ] **Step 1: Create the generate endpoint**

Create `roi-plus/app/api/jarvis/generate/route.ts`:

```typescript
import { NextResponse } from "next/server";
import { createServerSupabaseClient } from "@/lib/supabase/server";
import { generateInsights } from "@/lib/jarvis/insight-generator";

export async function POST() {
  const supabase = await createServerSupabaseClient();

  const { data: { user }, error: authError } = await supabase.auth.getUser();
  if (authError || !user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  // Get user's organization
  const { data: profile } = await supabase
    .from("users")
    .select("organization_id")
    .eq("id", user.id)
    .single();

  if (!profile?.organization_id) {
    return NextResponse.json({ error: "No organization found" }, { status: 400 });
  }

  const result = await generateInsights(user.id, profile.organization_id);

  return NextResponse.json({
    insights_generated: result.insights.length,
    model: result.model_used,
    tokens_used: result.tokens_used,
  });
}
```

- [ ] **Step 2: Create the dismiss endpoint**

Create `roi-plus/app/api/jarvis/dismiss/route.ts`:

```typescript
import { NextResponse } from "next/server";
import { createServerSupabaseClient } from "@/lib/supabase/server";

export async function POST(request: Request) {
  const supabase = await createServerSupabaseClient();

  const { data: { user }, error: authError } = await supabase.auth.getUser();
  if (authError || !user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const body = await request.json();
  const insightId = body.insight_id;

  if (!insightId) {
    return NextResponse.json({ error: "insight_id required" }, { status: 400 });
  }

  const { error } = await supabase
    .from("jarvis_insights")
    .update({ status: "dismissed" })
    .eq("id", insightId)
    .eq("user_id", user.id);

  if (error) {
    return NextResponse.json({ error: error.message }, { status: 500 });
  }

  return NextResponse.json({ success: true });
}
```

- [ ] **Step 3: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 4: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/app/api/jarvis/
git commit -m "feat: add Jarvis API routes for insight generation and dismissal"
```

---

### Task 5: Insight Hooks + Realtime

**Files:**
- Create: `roi-plus/hooks/use-insights.ts`
- Create: `roi-plus/hooks/use-realtime-insights.ts`

- [ ] **Step 1: Create the insights query hooks**

Create `roi-plus/hooks/use-insights.ts`:

```typescript
"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { createClient } from "@/lib/supabase/client";
import { useAuth } from "@/components/providers/auth-provider";
import { toast } from "sonner";

export function useInsights() {
  const { user } = useAuth();
  const supabase = createClient();

  return useQuery({
    queryKey: ["jarvis-insights", user?.id],
    queryFn: async () => {
      if (!user) return [];

      const { data, error } = await supabase
        .from("jarvis_insights")
        .select("*")
        .eq("user_id", user.id)
        .eq("status", "active")
        .order("urgency", { ascending: true })
        .order("created_at", { ascending: false });

      if (error) throw error;
      return data ?? [];
    },
    enabled: !!user,
    refetchInterval: 5 * 60 * 1000, // Refresh every 5 minutes
  });
}

export function useGenerateInsights() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async () => {
      const response = await fetch("/api/jarvis/generate", { method: "POST" });
      if (!response.ok) {
        const body = await response.json();
        throw new Error(body.error ?? "Failed to generate insights");
      }
      return response.json();
    },
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["jarvis-insights"] });
      if (data.insights_generated > 0) {
        toast.success(`Jarvis found ${data.insights_generated} insights`);
      } else {
        toast.info("All deals look good — no new insights");
      }
    },
    onError: (error: Error) => toast.error(error.message),
  });
}

export function useDismissInsight() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (insightId: string) => {
      const response = await fetch("/api/jarvis/dismiss", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ insight_id: insightId }),
      });
      if (!response.ok) throw new Error("Failed to dismiss insight");
      return response.json();
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["jarvis-insights"] });
    },
  });
}
```

- [ ] **Step 2: Create the realtime subscription hook**

Create `roi-plus/hooks/use-realtime-insights.ts`:

```typescript
"use client";

import { useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { createClient } from "@/lib/supabase/client";
import { useAuth } from "@/components/providers/auth-provider";

export function useRealtimeInsights() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const supabase = createClient();

  useEffect(() => {
    if (!user) return;

    const channel = supabase
      .channel("jarvis-insights-realtime")
      .on(
        "postgres_changes",
        {
          event: "INSERT",
          schema: "public",
          table: "jarvis_insights",
          filter: `user_id=eq.${user.id}`,
        },
        () => {
          queryClient.invalidateQueries({ queryKey: ["jarvis-insights"] });
        }
      )
      .subscribe();

    return () => {
      supabase.removeChannel(channel);
    };
  }, [user, queryClient, supabase]);
}
```

- [ ] **Step 3: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 4: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/hooks/use-insights.ts roi-plus/hooks/use-realtime-insights.ts
git commit -m "feat: add Jarvis insight hooks with TanStack Query and Supabase Realtime"
```

---

### Task 6: Jarvis Sidebar — Real Implementation

**Files:**
- Create: `roi-plus/components/modules/jarvis/insight-card.tsx`
- Create: `roi-plus/components/modules/jarvis/quick-action.tsx`
- Modify: `roi-plus/components/layout/jarvis-sidebar.tsx` — replace placeholder with real insights

- [ ] **Step 1: Create insight card component**

Create `roi-plus/components/modules/jarvis/insight-card.tsx`:

```typescript
"use client";

import { useRouter } from "next/navigation";
import { AlertTriangle, Info, AlertCircle, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useDismissInsight } from "@/hooks/use-insights";
import { cn } from "@/lib/utils";
import type { Database } from "@/types/database";

type Insight = Database["public"]["Tables"]["jarvis_insights"]["Row"];

const urgencyConfig = {
  critical: { icon: AlertCircle, color: "border-destructive/30 bg-destructive/5", iconColor: "text-destructive", label: "Critical" },
  warning: { icon: AlertTriangle, color: "border-warning/30 bg-warning/5", iconColor: "text-warning", label: "Warning" },
  info: { icon: Info, color: "border-border bg-muted/30", iconColor: "text-muted-foreground", label: "Info" },
};

interface InsightCardProps {
  insight: Insight;
}

export function InsightCard({ insight }: InsightCardProps) {
  const router = useRouter();
  const dismissMutation = useDismissInsight();
  const config = urgencyConfig[insight.urgency];
  const Icon = config.icon;

  const action = insight.suggested_action as { type: string; label: string; payload: Record<string, string> } | null;

  function handleAction() {
    if (!action) return;
    if (action.type === "navigate" && action.payload?.url) {
      router.push(action.payload.url);
    }
  }

  return (
    <div className={cn("rounded-lg border p-3 space-y-2", config.color)}>
      <div className="flex items-start gap-2">
        <Icon className={cn("h-4 w-4 mt-0.5 shrink-0", config.iconColor)} />
        <div className="flex-1 min-w-0">
          <p className="text-sm font-medium leading-snug">{insight.summary}</p>
          {insight.detail && (
            <p className="mt-1 text-xs text-muted-foreground leading-relaxed">{insight.detail}</p>
          )}
        </div>
        <Button
          variant="ghost"
          size="icon"
          className="h-5 w-5 shrink-0"
          onClick={() => dismissMutation.mutate(insight.id)}
        >
          <X className="h-3 w-3" />
        </Button>
      </div>
      {action && (
        <Button size="sm" variant="outline" className="w-full text-xs h-7" onClick={handleAction}>
          {action.label}
        </Button>
      )}
    </div>
  );
}
```

- [ ] **Step 2: Rewrite the Jarvis sidebar**

Read `roi-plus/components/layout/jarvis-sidebar.tsx` first. Then REPLACE its entire contents with a real implementation that:
- Uses `useInsights()` to fetch active insights
- Uses `useRealtimeInsights()` for live updates
- Uses `useGenerateInsights()` for a manual "Refresh" button
- Renders InsightCard for each insight, grouped by urgency (critical first)
- Shows "All clear" empty state when no insights
- Has a disabled input at the bottom (placeholder for Phase 4 workflows)
- Keeps the same component interface: `{ open: boolean; onClose: () => void }`

```typescript
"use client";

import { Sparkles, X, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { useInsights, useGenerateInsights } from "@/hooks/use-insights";
import { useRealtimeInsights } from "@/hooks/use-realtime-insights";
import { InsightCard } from "@/components/modules/jarvis/insight-card";
import { Skeleton } from "@/components/ui/skeleton";

interface JarvisSidebarProps {
  open: boolean;
  onClose: () => void;
}

export function JarvisSidebar({ open, onClose }: JarvisSidebarProps) {
  const { data: insights, isLoading } = useInsights();
  const generateInsights = useGenerateInsights();
  useRealtimeInsights();

  if (!open) return null;

  const criticalInsights = insights?.filter((i) => i.urgency === "critical") ?? [];
  const warningInsights = insights?.filter((i) => i.urgency === "warning") ?? [];
  const infoInsights = insights?.filter((i) => i.urgency === "info") ?? [];

  return (
    <aside className="flex h-screen w-80 flex-col border-l bg-card">
      {/* Header */}
      <div className="flex items-center justify-between border-b px-4 py-3">
        <div className="flex items-center gap-2">
          <div className="flex h-7 w-7 items-center justify-center rounded-full bg-primary">
            <Sparkles className="h-3.5 w-3.5 text-primary-foreground" />
          </div>
          <span className="text-sm font-semibold">Jarvis</span>
          {insights && insights.length > 0 && (
            <span className="rounded-full bg-primary/10 px-1.5 py-0.5 text-[10px] font-medium text-primary">
              {insights.length}
            </span>
          )}
        </div>
        <div className="flex items-center gap-1">
          <Button
            variant="ghost"
            size="icon"
            className="h-7 w-7"
            onClick={() => generateInsights.mutate()}
            disabled={generateInsights.isPending}
          >
            <RefreshCw className={cn("h-3.5 w-3.5", generateInsights.isPending && "animate-spin")} />
          </Button>
          <Button variant="ghost" size="icon" className="h-7 w-7" onClick={onClose}>
            <X className="h-4 w-4" />
          </Button>
        </div>
      </div>

      {/* Content */}
      <ScrollArea className="flex-1 p-3">
        {isLoading ? (
          <div className="space-y-3">
            {Array.from({ length: 3 }).map((_, i) => (
              <Skeleton key={i} className="h-20 w-full rounded-lg" />
            ))}
          </div>
        ) : !insights || insights.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-12 text-center">
            <Sparkles className="mb-3 h-8 w-8 text-muted-foreground/30" />
            <p className="text-sm font-medium text-muted-foreground">All clear</p>
            <p className="mt-1 text-xs text-muted-foreground/60">
              No issues detected. Click refresh to run a new analysis.
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            {criticalInsights.length > 0 && (
              <div className="space-y-2">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-destructive">
                  Critical ({criticalInsights.length})
                </p>
                {criticalInsights.map((insight) => (
                  <InsightCard key={insight.id} insight={insight} />
                ))}
              </div>
            )}
            {warningInsights.length > 0 && (
              <div className="space-y-2">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-warning">
                  Warnings ({warningInsights.length})
                </p>
                {warningInsights.map((insight) => (
                  <InsightCard key={insight.id} insight={insight} />
                ))}
              </div>
            )}
            {infoInsights.length > 0 && (
              <div className="space-y-2">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
                  Info ({infoInsights.length})
                </p>
                {infoInsights.map((insight) => (
                  <InsightCard key={insight.id} insight={insight} />
                ))}
              </div>
            )}
          </div>
        )}
      </ScrollArea>

      {/* Input — placeholder for Phase 4 workflows */}
      <div className="border-t p-3">
        <div className="flex items-center gap-2 rounded-lg border bg-background px-3 py-2">
          <input
            type="text"
            placeholder="Ask Jarvis anything..."
            className="flex-1 bg-transparent text-sm outline-none placeholder:text-muted-foreground/50"
            disabled
          />
        </div>
        <p className="mt-1 text-center text-[10px] text-muted-foreground/40">
          Natural language commands coming in Phase 4
        </p>
      </div>
    </aside>
  );
}
```

Note: You'll need to add `import { cn } from "@/lib/utils"` at the top.

- [ ] **Step 3: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 4: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/
git commit -m "feat: implement Jarvis sidebar with real insights, refresh, dismiss, and realtime updates"
```

---

### Task 7: Briefing Bar Component

**Files:**
- Create: `roi-plus/components/modules/jarvis/briefing-bar.tsx`

- [ ] **Step 1: Create the briefing bar**

Create `roi-plus/components/modules/jarvis/briefing-bar.tsx`:

```typescript
"use client";

import { useInsights } from "@/hooks/use-insights";
import { AlertCircle, AlertTriangle, Sparkles, ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";

interface BriefingBarProps {
  onOpenJarvis: () => void;
}

export function BriefingBar({ onOpenJarvis }: BriefingBarProps) {
  const { data: insights } = useInsights();

  // Show the most urgent insight
  const topInsight = insights?.[0];
  if (!topInsight) return null;

  const config = {
    critical: { icon: AlertCircle, bg: "bg-destructive/5 border-destructive/20", text: "text-destructive" },
    warning: { icon: AlertTriangle, bg: "bg-warning/5 border-warning/20", text: "text-warning" },
    info: { icon: Sparkles, bg: "bg-primary/5 border-primary/20", text: "text-primary" },
  }[topInsight.urgency];

  const Icon = config.icon;
  const totalCount = insights?.length ?? 0;

  return (
    <button
      onClick={onOpenJarvis}
      className={cn(
        "flex w-full items-center gap-3 rounded-lg border px-4 py-3 text-left transition-colors hover:bg-muted/50",
        config.bg
      )}
    >
      <Icon className={cn("h-4 w-4 shrink-0", config.text)} />
      <div className="flex-1 min-w-0">
        <p className="text-sm font-medium truncate">{topInsight.summary}</p>
      </div>
      {totalCount > 1 && (
        <span className="shrink-0 text-xs text-muted-foreground">
          +{totalCount - 1} more
        </span>
      )}
      <ChevronRight className="h-4 w-4 shrink-0 text-muted-foreground" />
    </button>
  );
}
```

This can be dropped into the Command Center page (Phase 5) or the dashboard layout. For now, just create the component.

- [ ] **Step 2: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 3: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/components/modules/jarvis/
git commit -m "feat: add Jarvis briefing bar component for top-of-page alerts"
```

---

### Task 8: Enable Supabase Realtime + Push + Smoke Test

**Files:** Configuration + push + test

- [ ] **Step 1: Enable Realtime on jarvis_insights table**

The user needs to enable Realtime on the `jarvis_insights` table in Supabase:
1. Go to Supabase Dashboard → Database → Replication
2. Under "Realtime", find the `jarvis_insights` table
3. Enable it for INSERT events

Alternatively, run this SQL in the Supabase SQL Editor:
```sql
alter publication supabase_realtime add table public.jarvis_insights;
```

- [ ] **Step 2: Push all Phase 3 changes**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones && git push
```

- [ ] **Step 3: Smoke test**

1. Sign in at the Vercel URL
2. Open the Jarvis sidebar (click the Sparkles button in top bar)
3. Click the refresh button (circular arrow) in the Jarvis sidebar header
4. If ANTHROPIC_API_KEY is configured: Jarvis should analyze your deals and show insights
5. If not configured: you should see a clear error message
6. Dismiss an insight by clicking the X — it should disappear
7. The briefing bar component is created but not yet wired into a page (that's Phase 5)

- [ ] **Step 4: Fix any issues and push**

```bash
git add roi-plus/ && git commit -m "fix: address Phase 3 smoke test issues" && git push
```
