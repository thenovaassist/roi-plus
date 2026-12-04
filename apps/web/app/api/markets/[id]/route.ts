import { NextResponse } from "next/server";
import { createServerSupabaseClient } from "@/lib/supabase/server";

export async function DELETE(_request: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const supabase = await createServerSupabaseClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const { data: profile } = await supabase.from("users").select("preferences").eq("id", user.id).single();
  const currentPrefs = (profile?.preferences as Record<string, any>) ?? {};
  const currentMarkets = currentPrefs.markets ?? { markets: [] };

  const newMarkets = currentMarkets.markets.filter((m: any) => m.id !== id);
  const wasPrimary = currentMarkets.primary_market_id === id;

  const newPrefs = {
    ...currentPrefs,
    markets: {
      primary_market_id: wasPrimary ? newMarkets[0]?.id : currentMarkets.primary_market_id,
      markets: newMarkets,
    },
  };

  await supabase.from("users").update({ preferences: newPrefs as any }).eq("id", user.id);
  return NextResponse.json({ success: true });
}
