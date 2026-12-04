import { NextResponse } from "next/server";
import { createServerSupabaseClient } from "@/lib/supabase/server";

export async function POST(request: Request) {
  const supabase = await createServerSupabaseClient();

  const { data: { user }, error: authError } = await supabase.auth.getUser();
  if (authError || !user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const body = await request.json();
  const insightId = body.insight_id;

  if (!insightId) {
    return NextResponse.json({ error: "insight_id required" }, { status: 400 });
  }

  const { error } = await supabase
    .from("jarvis_insights")
    .update({ status: "dismissed" })
    .eq("id", insightId)
    .eq("user_id", user.id);

  if (error) {
    return NextResponse.json({ error: error.message }, { status: 500 });
  }

  return NextResponse.json({ success: true });
}
