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
