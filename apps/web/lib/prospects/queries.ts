import { createClient } from "@/lib/supabase/client";

export async function fetchProspects(filters?: {
  stage?: string;
  source?: string;
  minScore?: number;
  search?: string;
}) {
  const supabase = createClient();

  let query = supabase
    .from("prospects")
    .select("*")
    .order("prospect_score", { ascending: false });

  if (filters?.stage && filters.stage !== "all") {
    query = query.eq("stage", filters.stage as any);
  }
  if (filters?.source && filters.source !== "all") {
    query = query.eq("source", filters.source as any);
  }
  if (filters?.minScore) {
    query = query.gte("prospect_score", filters.minScore);
  }
  if (filters?.search) {
    query = query.or(
      `owner_first_name.ilike.%${filters.search}%,owner_last_name.ilike.%${filters.search}%,property_address.ilike.%${filters.search}%`
    );
  }

  const { data, error } = await query.limit(200);
  if (error) throw error;
  return data;
}

export async function fetchProspect(id: string) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("prospects")
    .select("*")
    .eq("id", id)
    .single();
  if (error) throw error;
  return data;
}

export async function fetchProspectOutreach(prospectId: string) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("prospect_outreach")
    .select("*")
    .eq("prospect_id", prospectId)
    .order("created_at", { ascending: false });
  if (error) throw error;
  return data;
}

export async function fetchOutreachQueue() {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("prospects")
    .select("*")
    .eq("stage", "outreach")
    .in("outreach_status", ["drafted", "approved"])
    .order("prospect_score", { ascending: false });
  if (error) throw error;
  return data;
}

export async function fetchProspectStats() {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("prospects")
    .select("stage, outreach_status, prospect_score");
  if (error) throw error;

  const total = data?.length ?? 0;
  const byStage = (data ?? []).reduce((acc, p) => {
    acc[p.stage] = (acc[p.stage] ?? 0) + 1;
    return acc;
  }, {} as Record<string, number>);
  const inQueue = (data ?? []).filter(
    (p) => p.stage === "outreach" && (p.outreach_status === "drafted" || p.outreach_status === "approved")
  ).length;
  const avgScore = total > 0
    ? Math.round((data ?? []).reduce((sum, p) => sum + (p.prospect_score ?? 0), 0) / total)
    : 0;

  return { total, byStage, inQueue, avgScore };
}
