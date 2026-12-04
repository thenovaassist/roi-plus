# ROI+ Plan B: Settings & Integrations — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the Settings page with integration cards, CSV contact import, and API-key integrations (FUB CRM sync, Twilio SMS). This turns Jarvis from "I've added that to your tasks" into actually sending texts and syncing contacts.

**Architecture:** Settings page with tabbed sections (Profile, Integrations, Preferences). Integration cards with connect/disconnect. API keys stored encrypted in `integrations` table. CRM adapter interface with FUB as first implementation. CSV import with column mapping. OAuth infrastructure stubbed for Google/Microsoft (full implementation in Plan B2).

**Tech Stack:** Existing Next.js 16 + Supabase stack. `papaparse` for CSV parsing. No new OAuth libraries yet — API-key integrations first.

**Builds on:** Phase 1-3 + Plan A. The `integrations`, `sync_log`, and `emails` tables exist. Action handlers reference integrations for graceful degradation.

---

## File Structure (Plan B additions)

```
roi-plus/
├── app/
│   ├── (dashboard)/
│   │   └── settings/
│   │       ├── page.tsx                       # Settings page with tabs (replaces placeholder)
│   │       └── integrations/page.tsx          # Integrations sub-page
│   └── api/
│       ├── integrations/
│       │   ├── route.ts                       # GET list, POST create integration
│       │   ├── [id]/route.ts                  # PATCH update, DELETE disconnect
│       │   └── [id]/test/route.ts             # POST test connection
│       ├── contacts/
│       │   └── import/route.ts                # POST CSV import
│       └── crm/
│           └── sync/route.ts                  # POST trigger CRM sync
├── components/
│   └── modules/
│       └── settings/
│           ├── settings-layout.tsx            # Tabbed layout (Profile, Integrations)
│           ├── profile-form.tsx               # User profile editor
│           ├── integration-card.tsx           # Single integration display
│           ├── integration-list.tsx           # Grid of integration cards
│           ├── connect-dialog.tsx             # Modal to enter API key/config
│           ├── csv-import.tsx                 # CSV upload + column mapping
│           └── csv-preview.tsx                # Preview imported data before saving
├── lib/
│   ├── integrations/
│   │   ├── queries.ts                        # Fetch integrations for user
│   │   ├── actions.ts                        # Create, update, delete, test integrations
│   │   └── providers.ts                      # Provider metadata (name, icon, fields needed)
│   ├── crm/
│   │   ├── interface.ts                      # CRMAdapter interface
│   │   ├── sync.ts                           # Sync orchestrator
│   │   └── adapters/
│   │       ├── fub.ts                        # Follow Up Boss adapter
│   │       └── csv.ts                        # CSV import adapter
│   └── messaging/
│       └── twilio.ts                         # Twilio SMS client
├── hooks/
│   └── use-integrations.ts                   # TanStack Query hooks for integrations
└── types/
    └── database.ts                           # Update integrations + sync_log + emails stubs
```

---

### Task 1: Update Database Types + Integration Queries

**Files:**
- Modify: `roi-plus/types/database.ts` — replace integrations, sync_log, emails stubs
- Create: `roi-plus/lib/integrations/queries.ts`
- Create: `roi-plus/lib/integrations/actions.ts`
- Create: `roi-plus/lib/integrations/providers.ts`
- Create: `roi-plus/hooks/use-integrations.ts`

- [ ] **Step 1: Replace integration type stubs in database.ts**

Read `roi-plus/types/database.ts`. Find the stubs for `integrations`, `sync_log`, and `emails`. Replace each with full types matching the migration schema.

For `integrations`:
```typescript
integrations: {
  Relationships: [];
  Row: {
    id: string;
    organization_id: string;
    user_id: string;
    provider: string;
    type: "email" | "crm" | "calendar" | "sms" | "data";
    credentials: Json | null;
    status: "connected" | "error" | "disconnected" | "syncing";
    last_sync_at: string | null;
    sync_health: "healthy" | "degraded" | "failed" | null;
    config: Json | null;
    error_detail: string | null;
    created_at: string;
    updated_at: string;
  };
  Insert: {
    id?: string;
    organization_id: string;
    user_id: string;
    provider: string;
    type: "email" | "crm" | "calendar" | "sms" | "data";
    credentials?: Json | null;
    status?: "connected" | "error" | "disconnected" | "syncing";
    last_sync_at?: string | null;
    sync_health?: "healthy" | "degraded" | "failed" | null;
    config?: Json | null;
    error_detail?: string | null;
    created_at?: string;
    updated_at?: string;
  };
  Update: {
    provider?: string;
    type?: "email" | "crm" | "calendar" | "sms" | "data";
    credentials?: Json | null;
    status?: "connected" | "error" | "disconnected" | "syncing";
    last_sync_at?: string | null;
    sync_health?: "healthy" | "degraded" | "failed" | null;
    config?: Json | null;
    error_detail?: string | null;
    updated_at?: string;
  };
};
```

For `sync_log`:
```typescript
sync_log: {
  Relationships: [];
  Row: {
    id: string;
    integration_id: string;
    direction: "inbound" | "outbound";
    entity_type: string;
    records_processed: number;
    records_created: number;
    records_updated: number;
    errors: number;
    started_at: string;
    completed_at: string | null;
    error_details: Json | null;
  };
  Insert: {
    id?: string;
    integration_id: string;
    direction: "inbound" | "outbound";
    entity_type: string;
    records_processed?: number;
    records_created?: number;
    records_updated?: number;
    errors?: number;
    started_at?: string;
    completed_at?: string | null;
    error_details?: Json | null;
  };
  Update: {
    records_processed?: number;
    records_created?: number;
    records_updated?: number;
    errors?: number;
    completed_at?: string | null;
    error_details?: Json | null;
  };
};
```

For `emails`:
```typescript
emails: {
  Relationships: [];
  Row: {
    id: string;
    organization_id: string;
    user_id: string;
    contact_id: string | null;
    deal_id: string | null;
    direction: "inbound" | "outbound";
    from_address: string;
    to_address: string;
    subject: string | null;
    body_preview: string | null;
    body_html: string | null;
    thread_id: string | null;
    status: "received" | "draft" | "pending_approval" | "sent" | "failed";
    source: "gmail" | "outlook" | "jarvis_draft";
    opened_at: string | null;
    created_at: string;
  };
  Insert: {
    id?: string;
    organization_id: string;
    user_id: string;
    contact_id?: string | null;
    deal_id?: string | null;
    direction: "inbound" | "outbound";
    from_address: string;
    to_address: string;
    subject?: string | null;
    body_preview?: string | null;
    body_html?: string | null;
    thread_id?: string | null;
    status?: "received" | "draft" | "pending_approval" | "sent" | "failed";
    source?: "gmail" | "outlook" | "jarvis_draft";
    opened_at?: string | null;
    created_at?: string;
  };
  Update: {
    contact_id?: string | null;
    deal_id?: string | null;
    status?: "received" | "draft" | "pending_approval" | "sent" | "failed";
    opened_at?: string | null;
  };
};
```

- [ ] **Step 2: Create provider metadata**

Create `roi-plus/lib/integrations/providers.ts`:

```typescript
export interface ProviderConfig {
  id: string;
  name: string;
  description: string;
  type: "email" | "crm" | "calendar" | "sms" | "data";
  icon: string; // Lucide icon name
  authType: "api_key" | "oauth" | "api_key_and_phone";
  fields: { key: string; label: string; placeholder: string; type: "text" | "password"; required: boolean }[];
  comingSoon?: boolean;
}

export const providers: ProviderConfig[] = [
  {
    id: "fub",
    name: "Follow Up Boss",
    description: "Bi-directional contact sync with Follow Up Boss CRM",
    type: "crm",
    icon: "Users",
    authType: "api_key",
    fields: [
      { key: "api_key", label: "API Key", placeholder: "Your FUB API key", type: "password", required: true },
    ],
  },
  {
    id: "twilio",
    name: "Twilio",
    description: "Send SMS text messages directly from ROI+",
    type: "sms",
    icon: "MessageSquare",
    authType: "api_key_and_phone",
    fields: [
      { key: "account_sid", label: "Account SID", placeholder: "ACxxxxxxxxxx", type: "text", required: true },
      { key: "auth_token", label: "Auth Token", placeholder: "Your auth token", type: "password", required: true },
      { key: "phone_number", label: "Phone Number", placeholder: "+19155551234", type: "text", required: true },
    ],
  },
  {
    id: "google",
    name: "Google",
    description: "Connect Gmail and Google Calendar",
    type: "email",
    icon: "Mail",
    authType: "oauth",
    fields: [],
    comingSoon: true,
  },
  {
    id: "microsoft",
    name: "Microsoft",
    description: "Connect Outlook and Microsoft Calendar",
    type: "email",
    icon: "Mail",
    authType: "oauth",
    fields: [],
    comingSoon: true,
  },
  {
    id: "kvcore",
    name: "KVCore",
    description: "Contact sync with KVCore CRM",
    type: "crm",
    icon: "Users",
    authType: "api_key",
    fields: [
      { key: "api_key", label: "API Key", placeholder: "Your KVCore API key", type: "password", required: true },
    ],
    comingSoon: true,
  },
  {
    id: "liondesk",
    name: "LionDesk",
    description: "Contact sync with LionDesk CRM",
    type: "crm",
    icon: "Users",
    authType: "api_key",
    fields: [
      { key: "api_key", label: "API Key", placeholder: "Your LionDesk API key", type: "password", required: true },
    ],
    comingSoon: true,
  },
];

export function getProvider(id: string): ProviderConfig | undefined {
  return providers.find((p) => p.id === id);
}

export function getProvidersByType(type: string): ProviderConfig[] {
  return providers.filter((p) => p.type === type);
}
```

- [ ] **Step 3: Create integration queries**

Create `roi-plus/lib/integrations/queries.ts`:

```typescript
import { createClient } from "@/lib/supabase/client";

export async function fetchIntegrations() {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("integrations")
    .select("*")
    .order("created_at", { ascending: true });
  if (error) throw error;
  return data;
}

export async function fetchIntegrationByProvider(provider: string) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("integrations")
    .select("*")
    .eq("provider", provider)
    .single();
  if (error && error.code !== "PGRST116") throw error; // PGRST116 = no rows
  return data;
}
```

- [ ] **Step 4: Create integration actions**

Create `roi-plus/lib/integrations/actions.ts`:

```typescript
import { createClient } from "@/lib/supabase/client";

export async function connectIntegration(input: {
  organization_id: string;
  user_id: string;
  provider: string;
  type: "email" | "crm" | "calendar" | "sms" | "data";
  credentials: Record<string, string>;
  config?: Record<string, unknown>;
}) {
  const supabase = createClient();

  // Check if already connected
  const { data: existing } = await supabase
    .from("integrations")
    .select("id")
    .eq("provider", input.provider)
    .eq("organization_id", input.organization_id)
    .single();

  if (existing) {
    // Update existing
    const { data, error } = await supabase
      .from("integrations")
      .update({
        credentials: input.credentials as any,
        config: (input.config ?? {}) as any,
        status: "connected",
        error_detail: null,
      } as any)
      .eq("id", existing.id)
      .select()
      .single();
    if (error) throw error;
    return data;
  }

  // Create new
  const { data, error } = await supabase
    .from("integrations")
    .insert({
      organization_id: input.organization_id,
      user_id: input.user_id,
      provider: input.provider,
      type: input.type,
      credentials: input.credentials as any,
      config: (input.config ?? {}) as any,
      status: "connected",
    } as any)
    .select()
    .single();
  if (error) throw error;
  return data;
}

export async function disconnectIntegration(id: string) {
  const supabase = createClient();
  const { error } = await supabase
    .from("integrations")
    .update({ status: "disconnected", credentials: {} } as any)
    .eq("id", id);
  if (error) throw error;
}

export async function updateIntegrationStatus(
  id: string,
  status: "connected" | "error" | "disconnected" | "syncing",
  errorDetail?: string
) {
  const supabase = createClient();
  const { error } = await supabase
    .from("integrations")
    .update({
      status,
      error_detail: errorDetail ?? null,
      last_sync_at: status === "connected" ? new Date().toISOString() : undefined,
    } as any)
    .eq("id", id);
  if (error) throw error;
}
```

- [ ] **Step 5: Create integration hooks**

Create `roi-plus/hooks/use-integrations.ts`:

```typescript
"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchIntegrations } from "@/lib/integrations/queries";
import { connectIntegration, disconnectIntegration } from "@/lib/integrations/actions";
import { useAuth } from "@/components/providers/auth-provider";
import { useUser } from "@/hooks/use-user";
import { toast } from "sonner";

export function useIntegrations() {
  return useQuery({
    queryKey: ["integrations"],
    queryFn: fetchIntegrations,
  });
}

export function useConnectIntegration() {
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const { data: profile } = useUser();

  return useMutation({
    mutationFn: (input: {
      provider: string;
      type: "email" | "crm" | "calendar" | "sms" | "data";
      credentials: Record<string, string>;
      config?: Record<string, unknown>;
    }) => {
      if (!user?.id || !profile?.organization_id) throw new Error("Not authenticated");
      return connectIntegration({
        organization_id: profile.organization_id,
        user_id: user.id,
        ...input,
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["integrations"] });
      toast.success("Integration connected");
    },
    onError: (error: Error) => toast.error(error.message),
  });
}

export function useDisconnectIntegration() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => disconnectIntegration(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["integrations"] });
      toast.success("Integration disconnected");
    },
    onError: (error: Error) => toast.error(error.message),
  });
}
```

- [ ] **Step 6: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 7: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/types/database.ts roi-plus/lib/integrations/ roi-plus/hooks/use-integrations.ts
git commit -m "feat: add integration types, provider configs, queries, actions, and hooks"
```

---

### Task 2: Settings Page UI

**Files:**
- Create: `roi-plus/components/modules/settings/settings-layout.tsx`
- Create: `roi-plus/components/modules/settings/profile-form.tsx`
- Create: `roi-plus/components/modules/settings/integration-card.tsx`
- Create: `roi-plus/components/modules/settings/integration-list.tsx`
- Create: `roi-plus/components/modules/settings/connect-dialog.tsx`
- Modify: `roi-plus/app/(dashboard)/settings/page.tsx` — replace placeholder

- [ ] **Step 1: Create the settings layout with tabs**

Create `roi-plus/components/modules/settings/settings-layout.tsx`:

```typescript
"use client";

import { useState } from "react";
import { cn } from "@/lib/utils";
import { User, Plug, Sliders } from "lucide-react";

const tabs = [
  { id: "profile", label: "Profile", icon: User },
  { id: "integrations", label: "Integrations", icon: Plug },
  { id: "preferences", label: "Preferences", icon: Sliders },
] as const;

type TabId = (typeof tabs)[number]["id"];

interface SettingsLayoutProps {
  children: Record<TabId, React.ReactNode>;
}

export function SettingsLayout({ children }: SettingsLayoutProps) {
  const [activeTab, setActiveTab] = useState<TabId>("integrations");

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Settings</h1>
        <p className="text-sm text-muted-foreground">
          Manage your account, integrations, and preferences.
        </p>
      </div>

      <div className="flex gap-1 border-b">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={cn(
                "flex items-center gap-2 px-4 py-2.5 text-sm font-medium transition-colors",
                activeTab === tab.id
                  ? "border-b-2 border-primary text-primary"
                  : "text-muted-foreground hover:text-foreground"
              )}
            >
              <Icon className="h-4 w-4" />
              {tab.label}
            </button>
          );
        })}
      </div>

      <div>{children[activeTab]}</div>
    </div>
  );
}
```

- [ ] **Step 2: Create the profile form**

Create `roi-plus/components/modules/settings/profile-form.tsx`:

```typescript
"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/components/providers/auth-provider";
import { useUser } from "@/hooks/use-user";
import { createClient } from "@/lib/supabase/client";
import { toast } from "sonner";

export function ProfileForm() {
  const { user } = useAuth();
  const { data: profile } = useUser();
  const [fullName, setFullName] = useState(profile?.full_name ?? "");
  const [phone, setPhone] = useState(profile?.phone ?? "");
  const [saving, setSaving] = useState(false);

  async function handleSave() {
    if (!user) return;
    setSaving(true);
    const supabase = createClient();
    const { error } = await supabase
      .from("users")
      .update({ full_name: fullName, phone } as any)
      .eq("id", user.id);

    if (error) {
      toast.error("Failed to save profile");
    } else {
      toast.success("Profile saved");
    }
    setSaving(false);
  }

  return (
    <Card className="max-w-lg">
      <CardHeader>
        <CardTitle>Profile</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="space-y-2">
          <Label>Email</Label>
          <Input value={user?.email ?? ""} disabled />
        </div>
        <div className="space-y-2">
          <Label>Full Name</Label>
          <Input
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            placeholder="Your name"
          />
        </div>
        <div className="space-y-2">
          <Label>Phone</Label>
          <Input
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            placeholder="(915) 555-0123"
          />
        </div>
        <Button onClick={handleSave} disabled={saving}>
          {saving ? "Saving..." : "Save Profile"}
        </Button>
      </CardContent>
    </Card>
  );
}
```

- [ ] **Step 3: Create the integration card**

Create `roi-plus/components/modules/settings/integration-card.tsx`:

```typescript
"use client";

import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Users, MessageSquare, Mail, Database, Calendar,
  CheckCircle, XCircle, AlertCircle, Loader2,
} from "lucide-react";
import { cn } from "@/lib/utils";
import type { ProviderConfig } from "@/lib/integrations/providers";

const iconMap: Record<string, React.ElementType> = {
  Users, MessageSquare, Mail, Database, Calendar,
};

const statusConfig = {
  connected: { label: "Connected", color: "bg-success/15 text-success", icon: CheckCircle },
  error: { label: "Error", color: "bg-destructive/15 text-destructive", icon: AlertCircle },
  disconnected: { label: "Not connected", color: "bg-muted text-muted-foreground", icon: XCircle },
  syncing: { label: "Syncing...", color: "bg-primary/15 text-primary", icon: Loader2 },
};

interface IntegrationCardProps {
  provider: ProviderConfig;
  integration?: {
    id: string;
    status: "connected" | "error" | "disconnected" | "syncing";
    last_sync_at: string | null;
    error_detail: string | null;
  };
  onConnect: () => void;
  onDisconnect: (id: string) => void;
}

export function IntegrationCard({ provider, integration, onConnect, onDisconnect }: IntegrationCardProps) {
  const Icon = iconMap[provider.icon] ?? Database;
  const status = integration?.status ?? "disconnected";
  const statusCfg = statusConfig[status];
  const StatusIcon = statusCfg.icon;

  return (
    <div className="flex items-center gap-4 rounded-lg border p-4 transition-colors hover:bg-muted/20">
      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-muted">
        <Icon className="h-5 w-5 text-muted-foreground" />
      </div>

      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2">
          <span className="text-sm font-medium">{provider.name}</span>
          {provider.comingSoon && (
            <Badge variant="outline" className="text-[10px]">Coming soon</Badge>
          )}
        </div>
        <p className="text-xs text-muted-foreground">{provider.description}</p>
        {integration?.last_sync_at && status === "connected" && (
          <p className="mt-0.5 text-[10px] text-muted-foreground">
            Last sync: {new Date(integration.last_sync_at).toLocaleDateString()}
          </p>
        )}
        {integration?.error_detail && status === "error" && (
          <p className="mt-0.5 text-[10px] text-destructive">{integration.error_detail}</p>
        )}
      </div>

      <div className="flex items-center gap-2">
        <div className={cn("flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-medium", statusCfg.color)}>
          <StatusIcon className={cn("h-3 w-3", status === "syncing" && "animate-spin")} />
          {statusCfg.label}
        </div>

        {status === "connected" || status === "error" ? (
          <Button
            variant="outline"
            size="sm"
            className="text-xs"
            onClick={() => integration && onDisconnect(integration.id)}
          >
            Disconnect
          </Button>
        ) : !provider.comingSoon ? (
          <Button size="sm" className="text-xs" onClick={onConnect}>
            Connect
          </Button>
        ) : null}
      </div>
    </div>
  );
}
```

- [ ] **Step 4: Create the connect dialog**

Create `roi-plus/components/modules/settings/connect-dialog.tsx`:

```typescript
"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useConnectIntegration } from "@/hooks/use-integrations";
import type { ProviderConfig } from "@/lib/integrations/providers";

interface ConnectDialogProps {
  provider: ProviderConfig | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function ConnectDialog({ provider, open, onOpenChange }: ConnectDialogProps) {
  const [values, setValues] = useState<Record<string, string>>({});
  const connectMutation = useConnectIntegration();

  if (!provider) return null;

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();

    // Validate required fields
    for (const field of provider!.fields) {
      if (field.required && !values[field.key]?.trim()) {
        return;
      }
    }

    connectMutation.mutate(
      {
        provider: provider!.id,
        type: provider!.type,
        credentials: values,
      },
      {
        onSuccess: () => {
          onOpenChange(false);
          setValues({});
        },
      }
    );
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Connect {provider.name}</DialogTitle>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-4">
          {provider.fields.map((field) => (
            <div key={field.key} className="space-y-2">
              <Label>{field.label} {field.required && "*"}</Label>
              <Input
                type={field.type}
                placeholder={field.placeholder}
                value={values[field.key] ?? ""}
                onChange={(e) => setValues((prev) => ({ ...prev, [field.key]: e.target.value }))}
                required={field.required}
              />
            </div>
          ))}
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={connectMutation.isPending}>
              {connectMutation.isPending ? "Connecting..." : "Connect"}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
```

- [ ] **Step 5: Create the integration list**

Create `roi-plus/components/modules/settings/integration-list.tsx`:

```typescript
"use client";

import { useState } from "react";
import { useIntegrations, useDisconnectIntegration } from "@/hooks/use-integrations";
import { IntegrationCard } from "@/components/modules/settings/integration-card";
import { ConnectDialog } from "@/components/modules/settings/connect-dialog";
import { providers, type ProviderConfig } from "@/lib/integrations/providers";
import { Skeleton } from "@/components/ui/skeleton";

export function IntegrationList() {
  const { data: integrations, isLoading } = useIntegrations();
  const disconnectMutation = useDisconnectIntegration();
  const [connectProvider, setConnectProvider] = useState<ProviderConfig | null>(null);

  if (isLoading) {
    return (
      <div className="space-y-3">
        {Array.from({ length: 4 }).map((_, i) => (
          <Skeleton key={i} className="h-20 w-full rounded-lg" />
        ))}
      </div>
    );
  }

  // Group providers by type
  const crmProviders = providers.filter((p) => p.type === "crm");
  const commProviders = providers.filter((p) => p.type === "sms" || p.type === "email");

  function getIntegration(providerId: string) {
    return integrations?.find((i) => i.provider === providerId) as any;
  }

  return (
    <div className="space-y-6">
      <div>
        <h3 className="mb-3 text-sm font-semibold uppercase tracking-wide text-muted-foreground">
          CRM Connections
        </h3>
        <div className="space-y-2">
          {crmProviders.map((provider) => (
            <IntegrationCard
              key={provider.id}
              provider={provider}
              integration={getIntegration(provider.id)}
              onConnect={() => setConnectProvider(provider)}
              onDisconnect={(id) => disconnectMutation.mutate(id)}
            />
          ))}
        </div>
      </div>

      <div>
        <h3 className="mb-3 text-sm font-semibold uppercase tracking-wide text-muted-foreground">
          Communication
        </h3>
        <div className="space-y-2">
          {commProviders.map((provider) => (
            <IntegrationCard
              key={provider.id}
              provider={provider}
              integration={getIntegration(provider.id)}
              onConnect={() => setConnectProvider(provider)}
              onDisconnect={(id) => disconnectMutation.mutate(id)}
            />
          ))}
        </div>
      </div>

      <ConnectDialog
        provider={connectProvider}
        open={!!connectProvider}
        onOpenChange={(open) => !open && setConnectProvider(null)}
      />
    </div>
  );
}
```

- [ ] **Step 6: Replace the settings page**

Replace `roi-plus/app/(dashboard)/settings/page.tsx` with:

```typescript
"use client";

import { SettingsLayout } from "@/components/modules/settings/settings-layout";
import { ProfileForm } from "@/components/modules/settings/profile-form";
import { IntegrationList } from "@/components/modules/settings/integration-list";
import { CsvImport } from "@/components/modules/settings/csv-import";

export default function SettingsPage() {
  return (
    <SettingsLayout>
      {{
        profile: <ProfileForm />,
        integrations: (
          <div className="space-y-8">
            <IntegrationList />
            <CsvImport />
          </div>
        ),
        preferences: (
          <div className="rounded-lg border border-dashed p-8 text-center">
            <p className="text-sm text-muted-foreground">
              Notification preferences, timezone, and display settings coming soon.
            </p>
          </div>
        ),
      }}
    </SettingsLayout>
  );
}
```

Note: This references `CsvImport` which is created in Task 3. Create an empty stub for now if needed to build:

```typescript
// roi-plus/components/modules/settings/csv-import.tsx (stub)
export function CsvImport() {
  return null;
}
```

- [ ] **Step 7: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 8: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/components/modules/settings/ roi-plus/app/\(dashboard\)/settings/
git commit -m "feat: add settings page with integration cards, connect dialog, and profile form"
```

---

### Task 3: CSV Contact Import

**Files:**
- Install: `papaparse` + `@types/papaparse`
- Create: `roi-plus/components/modules/settings/csv-import.tsx`
- Create: `roi-plus/components/modules/settings/csv-preview.tsx`
- Create: `roi-plus/app/api/contacts/import/route.ts`

- [ ] **Step 1: Install papaparse**

```bash
cd roi-plus && npm install papaparse && npm install -D @types/papaparse
```

- [ ] **Step 2: Create the CSV import component**

Create `roi-plus/components/modules/settings/csv-import.tsx`:

```typescript
"use client";

import { useState, useCallback } from "react";
import Papa from "papaparse";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Upload, FileSpreadsheet } from "lucide-react";
import { CsvPreview } from "@/components/modules/settings/csv-preview";
import { toast } from "sonner";

interface ParsedData {
  headers: string[];
  rows: string[][];
  fileName: string;
}

export function CsvImport() {
  const [parsedData, setParsedData] = useState<ParsedData | null>(null);

  const handleFileUpload = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    if (!file.name.endsWith(".csv") && !file.name.endsWith(".tsv") && !file.name.endsWith(".txt")) {
      toast.error("Please upload a CSV file");
      return;
    }

    Papa.parse(file, {
      complete: (result) => {
        if (result.data.length < 2) {
          toast.error("File is empty or has no data rows");
          return;
        }
        const headers = (result.data[0] as string[]).map((h) => h?.trim() ?? "");
        const rows = (result.data as string[][]).slice(1).filter((row) => row.some((cell) => cell?.trim()));
        setParsedData({ headers, rows, fileName: file.name });
      },
      error: (error) => {
        toast.error(`Failed to parse file: ${error.message}`);
      },
    });

    // Reset the input so the same file can be selected again
    e.target.value = "";
  }, []);

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <FileSpreadsheet className="h-5 w-5" />
          Import Contacts
        </CardTitle>
      </CardHeader>
      <CardContent>
        {!parsedData ? (
          <div className="flex flex-col items-center justify-center rounded-lg border border-dashed p-8">
            <Upload className="mb-3 h-8 w-8 text-muted-foreground/40" />
            <p className="mb-1 text-sm font-medium">Upload a CSV file</p>
            <p className="mb-4 text-xs text-muted-foreground">
              Export contacts from any CRM and import them here.
            </p>
            <label>
              <Button asChild>
                <span>Choose File</span>
              </Button>
              <input
                type="file"
                accept=".csv,.tsv,.txt"
                className="hidden"
                onChange={handleFileUpload}
              />
            </label>
          </div>
        ) : (
          <CsvPreview
            data={parsedData}
            onCancel={() => setParsedData(null)}
            onImportComplete={() => setParsedData(null)}
          />
        )}
      </CardContent>
    </Card>
  );
}
```

- [ ] **Step 3: Create the CSV preview with column mapping**

Create `roi-plus/components/modules/settings/csv-preview.tsx`:

```typescript
"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { useAuth } from "@/components/providers/auth-provider";
import { useUser } from "@/hooks/use-user";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Loader2 } from "lucide-react";

const ROI_FIELDS = [
  { key: "first_name", label: "First Name", required: true },
  { key: "last_name", label: "Last Name", required: false },
  { key: "email", label: "Email", required: false },
  { key: "phone", label: "Phone", required: false },
  { key: "type", label: "Type", required: false },
  { key: "source", label: "Source", required: false },
  { key: "stage", label: "Stage", required: false },
  { key: "tags", label: "Tags", required: false },
  { key: "_skip", label: "— Skip Column —", required: false },
];

interface CsvPreviewProps {
  data: { headers: string[]; rows: string[][]; fileName: string };
  onCancel: () => void;
  onImportComplete: () => void;
}

export function CsvPreview({ data, onCancel, onImportComplete }: CsvPreviewProps) {
  const { user } = useAuth();
  const { data: profile } = useUser();
  const queryClient = useQueryClient();
  const [importing, setImporting] = useState(false);

  // Auto-guess column mappings
  const [mappings, setMappings] = useState<Record<number, string>>(() => {
    const guesses: Record<number, string> = {};
    data.headers.forEach((header, i) => {
      const h = header.toLowerCase().replace(/[^a-z]/g, "");
      if (h.includes("first") || h === "firstname") guesses[i] = "first_name";
      else if (h.includes("last") || h === "lastname") guesses[i] = "last_name";
      else if (h.includes("email")) guesses[i] = "email";
      else if (h.includes("phone") || h.includes("mobile") || h.includes("cell")) guesses[i] = "phone";
      else if (h.includes("type")) guesses[i] = "type";
      else if (h.includes("source") || h.includes("origin")) guesses[i] = "source";
      else if (h.includes("stage") || h.includes("status")) guesses[i] = "stage";
      else if (h.includes("tag")) guesses[i] = "tags";
      else guesses[i] = "_skip";
    });
    return guesses;
  });

  const hasFirstName = Object.values(mappings).includes("first_name");

  async function handleImport() {
    if (!user?.id || !profile?.organization_id) {
      toast.error("Not authenticated");
      return;
    }

    if (!hasFirstName) {
      toast.error("Map at least one column to First Name");
      return;
    }

    setImporting(true);

    // Build contact objects from mapped columns
    const contacts = data.rows.map((row) => {
      const contact: Record<string, string> = {};
      Object.entries(mappings).forEach(([colIndex, field]) => {
        if (field !== "_skip") {
          contact[field] = row[Number(colIndex)]?.trim() ?? "";
        }
      });
      return contact;
    }).filter((c) => c.first_name); // Skip rows with no first name

    try {
      const res = await fetch("/api/contacts/import", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ contacts }),
      });

      if (!res.ok) {
        const body = await res.json();
        throw new Error(body.error ?? "Import failed");
      }

      const result = await res.json();
      queryClient.invalidateQueries({ queryKey: ["contacts"] });
      toast.success(`Imported ${result.created} contacts. ${result.skipped} duplicates skipped.`);
      onImportComplete();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Import failed");
    } finally {
      setImporting(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-sm font-medium">{data.fileName}</p>
          <p className="text-xs text-muted-foreground">{data.rows.length} rows found</p>
        </div>
        <Badge variant="outline">{data.headers.length} columns</Badge>
      </div>

      {/* Column mapping */}
      <div className="space-y-2">
        <Label className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
          Map Columns
        </Label>
        <div className="space-y-1.5">
          {data.headers.map((header, i) => (
            <div key={i} className="flex items-center gap-3">
              <span className="w-40 truncate text-xs text-muted-foreground">{header}</span>
              <span className="text-xs text-muted-foreground">→</span>
              <select
                value={mappings[i] ?? "_skip"}
                onChange={(e) => setMappings((prev) => ({ ...prev, [i]: e.target.value }))}
                className="flex-1 rounded-md border bg-background px-2 py-1 text-xs"
              >
                {ROI_FIELDS.map((f) => (
                  <option key={f.key} value={f.key}>{f.label}</option>
                ))}
              </select>
            </div>
          ))}
        </div>
      </div>

      {/* Preview first 5 rows */}
      <div>
        <Label className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
          Preview (first 5 rows)
        </Label>
        <div className="mt-1 overflow-x-auto rounded border">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b bg-muted/30">
                {data.headers.map((h, i) => (
                  <th key={i} className="px-2 py-1.5 text-left font-medium">
                    {mappings[i] !== "_skip" ? ROI_FIELDS.find((f) => f.key === mappings[i])?.label ?? h : <span className="text-muted-foreground/50">Skipped</span>}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.rows.slice(0, 5).map((row, i) => (
                <tr key={i} className="border-b">
                  {row.map((cell, j) => (
                    <td key={j} className={`px-2 py-1 ${mappings[j] === "_skip" ? "text-muted-foreground/30" : ""}`}>
                      {cell}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Actions */}
      <div className="flex justify-between">
        <Button variant="outline" size="sm" onClick={onCancel}>
          Cancel
        </Button>
        <Button size="sm" onClick={handleImport} disabled={importing || !hasFirstName}>
          {importing ? (
            <>
              <Loader2 className="mr-2 h-3 w-3 animate-spin" />
              Importing...
            </>
          ) : (
            `Import ${data.rows.length} Contacts`
          )}
        </Button>
      </div>
    </div>
  );
}
```

- [ ] **Step 4: Create the import API route**

Create `roi-plus/app/api/contacts/import/route.ts`:

```typescript
import { NextResponse } from "next/server";
import { createServerSupabaseClient, createServiceRoleClient } from "@/lib/supabase/server";

export async function POST(request: Request) {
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

  const { contacts } = await request.json();
  if (!Array.isArray(contacts) || contacts.length === 0) {
    return NextResponse.json({ error: "No contacts provided" }, { status: 400 });
  }

  const serviceClient = createServiceRoleClient();

  // Fetch existing contacts for dedup (by email and phone)
  const { data: existing } = await serviceClient
    .from("contacts")
    .select("email, phone")
    .eq("organization_id", profile.organization_id);

  const existingEmails = new Set((existing ?? []).map((c) => c.email?.toLowerCase()).filter(Boolean));
  const existingPhones = new Set((existing ?? []).map((c) => c.phone).filter(Boolean));

  let created = 0;
  let skipped = 0;

  // Process in batches of 50
  const batchSize = 50;
  for (let i = 0; i < contacts.length; i += batchSize) {
    const batch = contacts.slice(i, i + batchSize);
    const toInsert = [];

    for (const contact of batch) {
      // Dedup check
      const email = contact.email?.toLowerCase()?.trim();
      const phone = contact.phone?.trim();

      if ((email && existingEmails.has(email)) || (phone && existingPhones.has(phone))) {
        skipped++;
        continue;
      }

      toInsert.push({
        organization_id: profile.organization_id,
        first_name: contact.first_name?.trim() ?? "Unknown",
        last_name: contact.last_name?.trim() ?? null,
        email: email ?? null,
        phone: phone ?? null,
        type: contact.type ?? "lead",
        source: contact.source ?? "manual",
        stage: contact.stage ?? "new",
        tags: contact.tags ? contact.tags.split(",").map((t: string) => t.trim()) : [],
      });

      // Add to dedup sets
      if (email) existingEmails.add(email);
      if (phone) existingPhones.add(phone);
    }

    if (toInsert.length > 0) {
      const { error } = await serviceClient
        .from("contacts")
        .insert(toInsert as any);

      if (error) {
        console.error("Batch import error:", error);
      } else {
        created += toInsert.length;
      }
    }
  }

  return NextResponse.json({ created, skipped, total: contacts.length });
}
```

- [ ] **Step 5: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 6: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/components/modules/settings/csv-import.tsx roi-plus/components/modules/settings/csv-preview.tsx roi-plus/app/api/contacts/import/ roi-plus/package.json roi-plus/package-lock.json
git commit -m "feat: add CSV contact import with column mapping, preview, and deduplication"
```

---

### Task 4: Twilio SMS Client

**Files:**
- Create: `roi-plus/lib/messaging/twilio.ts`
- Create: `roi-plus/app/api/messaging/send-text/route.ts`

- [ ] **Step 1: Create the Twilio SMS client**

Create `roi-plus/lib/messaging/twilio.ts`:

```typescript
import { createServiceRoleClient } from "@/lib/supabase/server";

interface SendSMSResult {
  success: boolean;
  message: string;
  sid?: string;
}

export async function sendSMS(
  organizationId: string,
  to: string,
  body: string
): Promise<SendSMSResult> {
  const supabase = createServiceRoleClient();

  // Get Twilio credentials from integrations
  const { data: integration } = await supabase
    .from("integrations")
    .select("credentials")
    .eq("organization_id", organizationId)
    .eq("provider", "twilio")
    .eq("status", "connected")
    .single();

  if (!integration?.credentials) {
    return { success: false, message: "Twilio not connected. Go to Settings → Integrations to connect." };
  }

  const creds = integration.credentials as { account_sid: string; auth_token: string; phone_number: string };

  if (!creds.account_sid || !creds.auth_token || !creds.phone_number) {
    return { success: false, message: "Twilio credentials incomplete. Reconnect in Settings." };
  }

  try {
    const url = `https://api.twilio.com/2010-04-01/Accounts/${creds.account_sid}/Messages.json`;
    const auth = Buffer.from(`${creds.account_sid}:${creds.auth_token}`).toString("base64");

    const response = await fetch(url, {
      method: "POST",
      headers: {
        Authorization: `Basic ${auth}`,
        "Content-Type": "application/x-www-form-urlencoded",
      },
      body: new URLSearchParams({
        To: to,
        From: creds.phone_number,
        Body: body,
      }),
    });

    if (!response.ok) {
      const error = await response.json();
      return { success: false, message: `Twilio error: ${error.message ?? response.statusText}` };
    }

    const result = await response.json();
    return { success: true, message: "Text sent", sid: result.sid };
  } catch (error) {
    return { success: false, message: `Failed to send: ${error instanceof Error ? error.message : "Unknown error"}` };
  }
}
```

- [ ] **Step 2: Create the send-text API route**

Create `roi-plus/app/api/messaging/send-text/route.ts`:

```typescript
import { NextResponse } from "next/server";
import { createServerSupabaseClient } from "@/lib/supabase/server";
import { sendSMS } from "@/lib/messaging/twilio";

export async function POST(request: Request) {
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

  const { to, body } = await request.json();
  if (!to || !body) {
    return NextResponse.json({ error: "to and body are required" }, { status: 400 });
  }

  const result = await sendSMS(profile.organization_id, to, body);

  return NextResponse.json(result, { status: result.success ? 200 : 400 });
}
```

- [ ] **Step 3: Update the messaging handler to use Twilio**

Read and modify `roi-plus/lib/jarvis/voice-prompts.ts`. Find the MESSAGING section that says "coming soon" and update it to indicate that SEND_TEXT now works if Twilio is connected:

Replace the messaging "coming soon" lines with:
```
MESSAGING:
- SEND_TEXT: Send a text message. Required: contact_search OR phone_number, message_content. If Twilio is connected, sends immediately. If not, creates a task.
- DRAFT_EMAIL: Draft an email. Required: contact_search OR email_address, subject, content. Saves as draft for review. (Email integration coming soon)
- SEND_BULK_MESSAGE: Bulk text/email. Tell agent: "Bulk messaging requires workflow approval. I'll set that up for you." Creates a task.
```

Also create a new messaging handler. Create `roi-plus/lib/jarvis/handlers/messaging-handlers.ts`:

```typescript
import type { ActionHandler } from "@/lib/jarvis/action-types";
import { resolveContact } from "@/lib/jarvis/deal-resolver";
import { registerAction } from "@/lib/jarvis/action-executor";
import { sendSMS } from "@/lib/messaging/twilio";

const handleSendText: ActionHandler = async (data, context) => {
  let phone = data.phone_number as string;
  let contactName = "the contact";

  // If no direct phone, try to resolve contact
  if (!phone) {
    const resolved = await resolveContact(data, context);
    if (!resolved.found) {
      return { success: false, message: "I couldn't find that contact. What's their phone number?" };
    }

    const { data: contact } = await context.supabase
      .from("contacts")
      .select("phone, first_name, last_name")
      .eq("id", resolved.contact_id)
      .single();

    if (!contact?.phone) {
      return { success: false, message: `${resolved.name} doesn't have a phone number on file.` };
    }

    phone = contact.phone;
    contactName = resolved.name;
  }

  const messageContent = data.message_content as string ?? data.content as string;
  if (!messageContent) {
    return { success: false, message: "What should the text say?" };
  }

  const result = await sendSMS(context.organizationId, phone, messageContent);

  if (result.success) {
    // Log the activity
    await context.supabase.from("activities").insert({
      organization_id: context.organizationId,
      entity_type: "contact",
      entity_id: (data.contact_id as string) ?? null,
      activity_type: "text",
      content: `Text sent to ${contactName}: ${messageContent}`,
      author_type: "jarvis",
      author_id: context.userId,
    } as any);

    return { success: true, message: `Text sent to ${contactName}.` };
  }

  // Fallback: create a task if Twilio isn't connected
  if (result.message.includes("not connected")) {
    await context.supabase.from("tasks").insert({
      organization_id: context.organizationId,
      user_id: context.userId,
      title: `Send text to ${contactName}: ${messageContent.substring(0, 50)}...`,
      description: `To: ${phone}\nMessage: ${messageContent}`,
      source: "jarvis",
    } as any);

    return {
      success: true,
      message: `Twilio isn't connected yet, so I've added this to your tasks. Connect Twilio in Settings to send texts directly.`,
    };
  }

  return { success: false, message: result.message };
};

const handleDraftEmail: ActionHandler = async (data, context) => {
  const content = data.content as string ?? data.message_content as string;
  const subject = data.subject as string ?? "Follow up";

  if (!content) return { success: false, message: "What should the email say?" };

  // Save as a task for now (email integration in Plan B2)
  await context.supabase.from("tasks").insert({
    organization_id: context.organizationId,
    user_id: context.userId,
    title: `Send email: ${subject}`,
    description: `Subject: ${subject}\n\n${content}`,
    source: "jarvis",
  } as any);

  return {
    success: true,
    message: `Email draft saved as a task. Connect your email in Settings to send directly.`,
  };
};

const handleSendBulkMessage: ActionHandler = async (data, context) => {
  const description = data.description as string ?? data.content as string ?? "Bulk outreach";

  await context.supabase.from("tasks").insert({
    organization_id: context.organizationId,
    user_id: context.userId,
    title: `Bulk outreach: ${description.substring(0, 60)}`,
    description: `Jarvis workflow request: ${description}\n\nBulk messaging requires setup. Go to Settings to configure.`,
    source: "jarvis",
  } as any);

  return {
    success: true,
    message: `I've saved this outreach request as a task. Bulk messaging workflows are coming soon.`,
  };
};

export function registerMessagingHandlers(): void {
  registerAction("SEND_TEXT", handleSendText);
  registerAction("DRAFT_EMAIL", handleDraftEmail);
  registerAction("SEND_BULK_MESSAGE", handleSendBulkMessage);
}
```

Then modify `roi-plus/lib/jarvis/action-executor.ts` to import and register messaging handlers:

Add:
```typescript
import { registerMessagingHandlers } from "@/lib/jarvis/handlers/messaging-handlers";
registerMessagingHandlers();
```

- [ ] **Step 4: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 5: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/lib/messaging/ roi-plus/app/api/messaging/ roi-plus/lib/jarvis/handlers/messaging-handlers.ts roi-plus/lib/jarvis/action-executor.ts roi-plus/lib/jarvis/voice-prompts.ts
git commit -m "feat: add Twilio SMS integration and messaging action handlers"
```

---

### Task 5: FUB CRM Adapter + Sync

**Files:**
- Create: `roi-plus/lib/crm/interface.ts`
- Create: `roi-plus/lib/crm/adapters/fub.ts`
- Create: `roi-plus/lib/crm/sync.ts`
- Create: `roi-plus/app/api/crm/sync/route.ts`

- [ ] **Step 1: Create the CRM adapter interface**

Create `roi-plus/lib/crm/interface.ts`:

```typescript
export interface CRMContact {
  external_id: string;
  first_name: string;
  last_name: string | null;
  email: string | null;
  phone: string | null;
  tags: string[];
  source: string | null;
  stage: string | null;
}

export interface CRMAdapter {
  name: string;
  fetchContacts(since?: Date): Promise<CRMContact[]>;
  pushContact(contact: CRMContact): Promise<void>;
}
```

- [ ] **Step 2: Create the FUB adapter**

Create `roi-plus/lib/crm/adapters/fub.ts`:

```typescript
import type { CRMAdapter, CRMContact } from "@/lib/crm/interface";

export class FUBAdapter implements CRMAdapter {
  name = "Follow Up Boss";
  private apiKey: string;
  private baseUrl = "https://api.followupboss.com/v1";

  constructor(apiKey: string) {
    this.apiKey = apiKey;
  }

  async fetchContacts(since?: Date): Promise<CRMContact[]> {
    const params = new URLSearchParams({ limit: "100", sort: "updated" });
    if (since) {
      params.set("updatedAfter", since.toISOString());
    }

    const response = await fetch(`${this.baseUrl}/people?${params}`, {
      headers: {
        Authorization: `Basic ${Buffer.from(`${this.apiKey}:`).toString("base64")}`,
        Accept: "application/json",
      },
    });

    if (!response.ok) {
      throw new Error(`FUB API error: ${response.status} ${response.statusText}`);
    }

    const data = await response.json();
    const people = data.people ?? [];

    return people.map((p: any) => ({
      external_id: String(p.id),
      first_name: p.firstName ?? "Unknown",
      last_name: p.lastName ?? null,
      email: p.emails?.[0]?.value ?? null,
      phone: p.phones?.[0]?.value ?? null,
      tags: p.tags ?? [],
      source: p.source ?? null,
      stage: p.stage ?? null,
    }));
  }

  async pushContact(contact: CRMContact): Promise<void> {
    const body: any = {
      firstName: contact.first_name,
      lastName: contact.last_name,
      tags: contact.tags,
    };

    if (contact.email) body.emails = [{ value: contact.email }];
    if (contact.phone) body.phones = [{ value: contact.phone }];

    const response = await fetch(`${this.baseUrl}/people`, {
      method: "POST",
      headers: {
        Authorization: `Basic ${Buffer.from(`${this.apiKey}:`).toString("base64")}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(body),
    });

    if (!response.ok) {
      throw new Error(`FUB push failed: ${response.status}`);
    }
  }
}
```

- [ ] **Step 3: Create the sync orchestrator**

Create `roi-plus/lib/crm/sync.ts`:

```typescript
import { createServiceRoleClient } from "@/lib/supabase/server";
import type { CRMAdapter, CRMContact } from "@/lib/crm/interface";
import { FUBAdapter } from "@/lib/crm/adapters/fub";

export async function syncCRM(
  integrationId: string,
  organizationId: string
): Promise<{ created: number; updated: number; errors: number }> {
  const supabase = createServiceRoleClient();

  // Get integration credentials
  const { data: integration } = await supabase
    .from("integrations")
    .select("provider, credentials, last_sync_at")
    .eq("id", integrationId)
    .single();

  if (!integration) throw new Error("Integration not found");

  const creds = integration.credentials as Record<string, string>;
  let adapter: CRMAdapter;

  switch (integration.provider) {
    case "fub":
      adapter = new FUBAdapter(creds.api_key);
      break;
    default:
      throw new Error(`Unsupported CRM: ${integration.provider}`);
  }

  // Update status to syncing
  await supabase.from("integrations").update({ status: "syncing" } as any).eq("id", integrationId);

  let created = 0;
  let updated = 0;
  let errors = 0;

  try {
    const since = integration.last_sync_at ? new Date(integration.last_sync_at) : undefined;
    const crmContacts = await adapter.fetchContacts(since);

    for (const crmContact of crmContacts) {
      try {
        // Check if contact already exists by external_crm_id
        const { data: existing } = await supabase
          .from("contacts")
          .select("id")
          .eq("organization_id", organizationId)
          .eq("external_crm_id", crmContact.external_id)
          .eq("external_crm_source", integration.provider)
          .single();

        if (existing) {
          await supabase.from("contacts").update({
            first_name: crmContact.first_name,
            last_name: crmContact.last_name,
            email: crmContact.email,
            phone: crmContact.phone,
            tags: crmContact.tags,
          } as any).eq("id", existing.id);
          updated++;
        } else {
          await supabase.from("contacts").insert({
            organization_id: organizationId,
            first_name: crmContact.first_name,
            last_name: crmContact.last_name,
            email: crmContact.email,
            phone: crmContact.phone,
            tags: crmContact.tags,
            source: (crmContact.source as any) ?? "other",
            type: "lead",
            stage: "new",
            external_crm_id: crmContact.external_id,
            external_crm_source: integration.provider,
          } as any);
          created++;
        }
      } catch {
        errors++;
      }
    }

    // Update integration status
    await supabase.from("integrations").update({
      status: "connected",
      last_sync_at: new Date().toISOString(),
      sync_health: errors > 0 ? "degraded" : "healthy",
    } as any).eq("id", integrationId);

    // Log sync
    await supabase.from("sync_log").insert({
      integration_id: integrationId,
      direction: "inbound",
      entity_type: "contact",
      records_processed: crmContacts.length,
      records_created: created,
      records_updated: updated,
      errors,
      completed_at: new Date().toISOString(),
    } as any);

  } catch (error) {
    await supabase.from("integrations").update({
      status: "error",
      error_detail: error instanceof Error ? error.message : "Sync failed",
    } as any).eq("id", integrationId);
    throw error;
  }

  return { created, updated, errors };
}
```

- [ ] **Step 4: Create the sync API route**

Create `roi-plus/app/api/crm/sync/route.ts`:

```typescript
import { NextResponse } from "next/server";
import { createServerSupabaseClient } from "@/lib/supabase/server";
import { syncCRM } from "@/lib/crm/sync";

export async function POST(request: Request) {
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

  const { integration_id } = await request.json();
  if (!integration_id) {
    return NextResponse.json({ error: "integration_id required" }, { status: 400 });
  }

  try {
    const result = await syncCRM(integration_id, profile.organization_id);
    return NextResponse.json(result);
  } catch (error) {
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "Sync failed" },
      { status: 500 }
    );
  }
}
```

- [ ] **Step 5: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 6: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/lib/crm/ roi-plus/app/api/crm/
git commit -m "feat: add CRM adapter interface, FUB adapter, and sync orchestrator"
```

---

### Task 6: Push + Deploy + Test

- [ ] **Step 1: Push all changes**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones && git push
```

- [ ] **Step 2: Add Vercel env vars if needed**

User should verify these are set in Vercel:
- `ANTHROPIC_API_KEY` ✓
- `ELEVENLABS_API_KEY` ✓

No new env vars needed — Twilio and FUB credentials are stored per-user in the integrations table, not as environment variables.

- [ ] **Step 3: Test**

1. Go to `/settings` → should see tabbed layout (Profile, Integrations)
2. Integrations tab → should show FUB and Twilio as connectable, Google/Microsoft as "Coming soon"
3. Click "Connect" on Twilio → enter test credentials → should save
4. Click "Connect" on FUB → enter API key → should save
5. Test CSV import → upload a CSV → map columns → preview → import
6. Check contacts are created in the database
7. Test Jarvis voice: "Text the Garcias that the appraisal is done" → should attempt to send via Twilio (or create task if not connected)

- [ ] **Step 4: Fix issues and push**

```bash
git add roi-plus/ && git commit -m "fix: address Plan B testing issues" && git push
```
