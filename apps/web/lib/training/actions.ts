import { createClient } from "@/lib/supabase/client";

export async function createSession(input: {
  organization_id: string;
  user_id: string;
  scenario_id: string;
  scenario_title: string;
  scenario_type: string;
  difficulty: string;
  deal_id?: string;
}) {
  const supabase = createClient();
  const { data, error } = await supabase.from("roleplay_sessions").insert(input as any).select().single();
  if (error) throw error;
  return data;
}

export async function saveSessionResults(sessionId: string, results: {
  overall_stars: number;
  connection_stars: number;
  discovery_stars: number;
  presentation_stars: number;
  close_stars: number;
  feedback_positive: string;
  feedback_improve: string;
  feedback_encourage: string;
  top_moments: string[];
  transcript: string;
  duration_seconds: number;
}) {
  const supabase = createClient();
  const { data, error } = await supabase.from("roleplay_sessions").update(results as any).eq("id", sessionId).select().single();
  if (error) throw error;
  return data;
}
