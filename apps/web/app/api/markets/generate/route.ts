import { NextResponse } from "next/server";
import { createServerSupabaseClient } from "@/lib/supabase/server";
import { generateMarketProfile } from "@/lib/markets/generator";

export async function POST(request: Request) {
  const supabase = await createServerSupabaseClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const { city, state, submarkets } = await request.json();
  if (!city || !state) {
    return NextResponse.json({ error: "city and state are required" }, { status: 400 });
  }

  try {
    const profile = await generateMarketProfile(city, state, Array.isArray(submarkets) ? submarkets : []);
    return NextResponse.json({ profile });
  } catch (error) {
    return NextResponse.json({ error: error instanceof Error ? error.message : "Generation failed" }, { status: 500 });
  }
}
