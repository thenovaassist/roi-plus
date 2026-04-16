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

  const result = await generateInsights(user.id, profile.organization_id);

  return NextResponse.json({
    insights_generated: result.insights.length,
    model: result.model_used,
    tokens_used: result.tokens_used,
  });
}
