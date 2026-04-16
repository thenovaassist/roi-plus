import { createClient } from "@/lib/supabase/client";

export async function fetchDeals(status?: "active" | "pending" | "closed" | "fallen_through" | "archived" | "all") {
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

export async function fetchActivities(entityType: "deal" | "contact", entityId: string) {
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
