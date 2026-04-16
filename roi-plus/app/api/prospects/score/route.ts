import { NextResponse } from "next/server";
import { createServerSupabaseClient, createServiceRoleClient } from "@/lib/supabase/server";
import { scoreProspects } from "@/lib/prospects/scoring";

export async function POST(request: Request) {
  const supabase = await createServerSupabaseClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const { data: profile } = await supabase.from("users").select("organization_id").eq("id", user.id).single();
  if (!profile?.organization_id) return NextResponse.json({ error: "No organization" }, { status: 400 });

  const { prospect_ids } = await request.json();
  const serviceClient = createServiceRoleClient();

  // Fetch prospects to score
  let query = serviceClient.from("prospects").select("id, owner_first_name, owner_last_name, property_address, estimated_value, equity_percent, ownership_years, source, motivation_signals").eq("organization_id", profile.organization_id);

  if (prospect_ids && Array.isArray(prospect_ids) && prospect_ids.length > 0) {
    query = query.in("id", prospect_ids);
  } else {
    query = query.eq("prospect_score", 0).limit(50); // Only score unscored prospects
  }

  const { data: prospects } = await query;
  if (!prospects || prospects.length === 0) {
    return NextResponse.json({ scored: 0, message: "No prospects to score" });
  }

  const scored = await scoreProspects(prospects);

  // Update scores in database
  for (const s of scored) {
    await serviceClient.from("prospects").update({
      prospect_score: s.score,
      ai_summary: s.summary,
      stage: s.score < 20 ? "archived" : s.score >= 50 ? "outreach" : "new",
    } as any).eq("id", s.id);
  }

  return NextResponse.json({ scored: scored.length, message: `Scored ${scored.length} prospects` });
}
