import { createClient } from "@/lib/supabase/client";

export async function fetchScenarios(filters?: { type?: string; difficulty?: string; tag?: string }) {
  const supabase = createClient();
  let query = supabase.from("roleplay_scenarios").select("*").order("sort_order", { ascending: true });

  if (filters?.type && filters.type !== "all") query = query.eq("scenario_type", filters.type as any);
  if (filters?.difficulty && filters.difficulty !== "all") query = query.eq("difficulty", filters.difficulty as any);
  if (filters?.tag) query = query.contains("tags", [filters.tag]);

  const { data, error } = await query;
  if (error) throw error;
  return data;
}

export async function fetchScenario(id: string) {
  const supabase = createClient();
  const { data, error } = await supabase.from("roleplay_scenarios").select("*").eq("id", id).single();
  if (error) throw error;
  return data;
}

export async function fetchSessions(userId: string) {
  const supabase = createClient();
  const { data, error } = await supabase.from("roleplay_sessions").select("*").eq("user_id", userId).order("created_at", { ascending: false }).limit(50);
  if (error) throw error;
  return data;
}

export async function fetchSessionsForScenario(scenarioId: string, userId: string) {
  const supabase = createClient();
  const { data, error } = await supabase.from("roleplay_sessions").select("*").eq("scenario_id", scenarioId).eq("user_id", userId).order("created_at", { ascending: false }).limit(10);
  if (error) throw error;
  return data;
}

export async function fetchTrainingStats(userId: string) {
  const supabase = createClient();
  const { data, error } = await supabase.from("roleplay_sessions").select("overall_stars, connection_stars, discovery_stars, presentation_stars, close_stars, scenario_type, created_at").eq("user_id", userId);
  if (error) throw error;

  const sessions = data ?? [];
  const totalSessions = sessions.length;
  if (totalSessions === 0) return { totalSessions: 0, avgStars: 0, avgConnection: 0, avgDiscovery: 0, avgPresentation: 0, avgClose: 0, recentTrend: 0 };

  const avg = (arr: number[]) => arr.length > 0 ? Number((arr.reduce((a, b) => a + b, 0) / arr.length).toFixed(1)) : 0;

  return {
    totalSessions,
    avgStars: avg(sessions.map((s) => s.overall_stars)),
    avgConnection: avg(sessions.map((s) => s.connection_stars)),
    avgDiscovery: avg(sessions.map((s) => s.discovery_stars)),
    avgPresentation: avg(sessions.map((s) => s.presentation_stars)),
    avgClose: avg(sessions.map((s) => s.close_stars)),
    recentTrend: sessions.length >= 5 ? avg(sessions.slice(0, 5).map((s) => s.overall_stars)) - avg(sessions.slice(-5).map((s) => s.overall_stars)) : 0,
  };
}
