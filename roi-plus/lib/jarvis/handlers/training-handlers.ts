import type { ActionHandler } from "@/lib/jarvis/action-types";
import { registerAction } from "@/lib/jarvis/action-executor";

const handleStartRoleplay: ActionHandler = async (data, context) => {
  const scenarioType = (data.scenario_type as string) ?? (data.type as string) ?? "";
  const topic = (data.topic as string) ?? "";

  // Search for matching scenario
  const { data: scenarios } = await (context.supabase
    .from("roleplay_scenarios")
    .select("id, title, scenario_type, difficulty")
    .order("sort_order", { ascending: true })
    .limit(5) as any);

  let match = scenarios?.find((s: any) =>
    s.title.toLowerCase().includes(topic.toLowerCase()) ||
    s.scenario_type === scenarioType.toLowerCase()
  );

  if (!match && scenarios && scenarios.length > 0) {
    match = scenarios[0];
  }

  if (match) {
    return {
      success: true,
      message: `Great choice! Head to the Training section to start "${match.title}". It's a ${match.difficulty} level ${match.scenario_type} scenario.`,
      data: { scenario_id: match.id, url: `/training/session/${match.id}` },
    };
  }

  return {
    success: true,
    message: "Head to the Training section to browse all 40 scenarios. You can filter by type — listing, buyer, wholesaling, prospecting, or difficult conversations.",
    data: { url: "/training" },
  };
};

const handleSuggestPractice: ActionHandler = async (data, context) => {
  // Check what the agent is weakest at
  const { data: sessions } = await (context.supabase
    .from("roleplay_sessions")
    .select("connection_stars, discovery_stars, presentation_stars, close_stars, scenario_type")
    .eq("user_id", context.userId)
    .order("created_at", { ascending: false })
    .limit(10) as any);

  if (!sessions || sessions.length === 0) {
    return {
      success: true,
      message: "You haven't practiced yet! Start with 'Listing Presentation — Warm Referral' — it's a great beginner scenario to build confidence.",
      data: { url: "/training/session/listing_warm_referral" },
    };
  }

  const avg = (arr: number[]) => arr.reduce((a, b) => a + b, 0) / arr.length;
  const scores = {
    connection: avg(sessions.map((s: any) => s.connection_stars)),
    discovery: avg(sessions.map((s: any) => s.discovery_stars)),
    presentation: avg(sessions.map((s: any) => s.presentation_stars)),
    close: avg(sessions.map((s: any) => s.close_stars)),
  };

  const weakest = Object.entries(scores).sort((a, b) => a[1] - b[1])[0];
  const suggestions: Record<string, string> = {
    connection: "Try 'Angry Seller' or 'Death in Family' — they'll push your empathy skills.",
    discovery: "Practice 'First-Time Buyer Consultation' or 'Distressed Seller' — great for asking better questions.",
    presentation: "Try 'Commission Objection' or 'FSBO Conversion' — they'll sharpen your value proposition.",
    close: "Practice 'Not Ready Yet' or 'I Need to Think About It' — perfect for closing skills.",
  };

  return {
    success: true,
    message: `Your ${weakest[0]} score is ${weakest[1].toFixed(1)} stars — that's your biggest growth area. ${suggestions[weakest[0]] ?? "Head to the Training section for scenarios."}`,
  };
};

const handleGetTrainingStats: ActionHandler = async (data, context) => {
  const { data: sessions } = await (context.supabase
    .from("roleplay_sessions")
    .select("overall_stars, created_at")
    .eq("user_id", context.userId)
    .order("created_at", { ascending: false }) as any);

  if (!sessions || sessions.length === 0) {
    return { success: true, message: "No training sessions yet. Head to the Role-Play Lab to start practicing!" };
  }

  const totalSessions = sessions.length;
  const avgStars = (sessions.reduce((sum: number, s: any) => sum + s.overall_stars, 0) / totalSessions).toFixed(1);
  const recentAvg = sessions.length >= 5
    ? (sessions.slice(0, 5).reduce((sum: number, s: any) => sum + s.overall_stars, 0) / 5).toFixed(1)
    : avgStars;

  return {
    success: true,
    message: `You've completed ${totalSessions} practice sessions with a ${avgStars}-star average. Your last 5 sessions averaged ${recentAvg} stars.${Number(recentAvg) > Number(avgStars) ? " You're trending up!" : ""}`,
  };
};

export function registerTrainingHandlers(): void {
  registerAction("START_ROLEPLAY", handleStartRoleplay);
  registerAction("SUGGEST_PRACTICE", handleSuggestPractice);
  registerAction("GET_TRAINING_STATS", handleGetTrainingStats);
}
