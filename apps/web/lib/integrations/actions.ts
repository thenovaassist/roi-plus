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
