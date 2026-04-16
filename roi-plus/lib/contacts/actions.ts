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
