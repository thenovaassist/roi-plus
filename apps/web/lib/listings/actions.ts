import { createClient } from "@/lib/supabase/client";

export async function createListingContent(input: {
  organization_id: string;
  user_id: string;
  deal_id?: string;
  property_address: string;
  property_data: Record<string, unknown>;
  mls_description?: string;
  instagram_caption?: string;
  facebook_post?: string;
  tiktok_script?: string;
  email_campaign?: string;
  flyer_copy?: string;
  followup_sequence?: string;
  tour_script?: string;
}) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("listing_content")
    .insert(input as any)
    .select()
    .single();
  if (error) throw error;
  return data;
}

export async function updateListingContent(id: string, updates: Record<string, unknown>) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("listing_content")
    .update(updates as any)
    .eq("id", id)
    .select()
    .single();
  if (error) throw error;
  return data;
}
