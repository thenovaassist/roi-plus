import { NextResponse } from "next/server";
import { createServerSupabaseClient } from "@/lib/supabase/server";
import { scoreSession } from "@/lib/training/scoring";
import { saveSessionResults } from "@/lib/training/actions";

export async function POST(request: Request) {
  const supabase = await createServerSupabaseClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (!user)
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const { session_id, transcript, scenario_id, duration_seconds } =
    await request.json();

  if (!session_id || !transcript || !scenario_id) {
    return NextResponse.json(
      { error: "Missing required fields: session_id, transcript, scenario_id" },
      { status: 400 }
    );
  }

  // Fetch scenario for scoring context
  const { data: scenario, error: scenarioError } = await supabase
    .from("roleplay_scenarios")
    .select("title, description, success_criteria, focus_areas")
    .eq("id", scenario_id)
    .single();

  if (scenarioError || !scenario) {
    return NextResponse.json(
      { error: "Scenario not found" },
      { status: 404 }
    );
  }

  // Score the transcript with Claude
  const results = await scoreSession(transcript, {
    title: scenario.title,
    description: scenario.description,
    success_criteria: scenario.success_criteria,
    focus_areas: scenario.focus_areas,
  });

  // Save results to the session
  const saved = await saveSessionResults(session_id, {
    ...results,
    transcript,
    duration_seconds: duration_seconds ?? 0,
  });

  return NextResponse.json(saved);
}
