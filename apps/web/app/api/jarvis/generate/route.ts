import { NextResponse } from "next/server";
import { createServerSupabaseClient } from "@/lib/supabase/server";
import { generateInsights } from "@/lib/jarvis/insight-generator";

export async function POST() {
  const supabase = await createServerSupabaseClient();

  const { data: { user }, error: authError } = await supabase.auth.getUser();
  if (authError || !user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  // Get user's organization
  const { data: profile } = await supabase
    .from("users")
    .select("organization_id")
    .eq("id", user.id)
    .single();

  if (!profile?.organization_id) {
    return NextResponse.json({ error: "No organization found" }, { status: 400 });
  }

  // Check for recent generation (rate limit: 1 per 2 minutes)
  const { data: recentInsights } = await supabase
    .from("jarvis_insights")
    .select("created_at")
    .eq("user_id", user.id)
    .order("created_at", { ascending: false })
    .limit(1);

  if (recentInsights && recentInsights.length > 0) {
    const lastGenerated = new Date(recentInsights[0].created_at);
    const twoMinutesAgo = new Date(Date.now() - 2 * 60 * 1000);
    if (lastGenerated > twoMinutesAgo) {
      return NextResponse.json({
        insights_generated: 0,
        model: "rate_limited",
        tokens_used: 0,
        message: "Insights were generated recently. Try again in a couple minutes.",
      });
    }
  }

  const result = await generateInsights(user.id, profile.organization_id);

  return NextResponse.json({
    insights_generated: result.insights.length,
    model: result.model_used,
    tokens_used: result.tokens_used,
  });
}
