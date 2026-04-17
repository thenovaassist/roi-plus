import { createClient } from "@/lib/supabase/client";

export async function fetchListingContents() {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("listing_content")
    .select("id, property_address, property_data, deal_id, created_at, updated_at, mls_description, instagram_caption, facebook_post, tiktok_script, email_campaign, flyer_copy, followup_sequence, tour_script")
    .order("created_at", { ascending: false });
  if (error) throw error;
  return data;
}

export async function fetchListingContent(id: string) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("listing_content")
    .select("*")
    .eq("id", id)
    .single();
  if (error) throw error;
  return data;
}
