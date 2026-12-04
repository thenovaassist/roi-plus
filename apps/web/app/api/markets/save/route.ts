import { NextResponse } from "next/server";
import { createServerSupabaseClient } from "@/lib/supabase/server";

export async function POST(request: Request) {
  const supabase = await createServerSupabaseClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const { market } = await request.json();
  if (!market || !market.city || !market.state || !market.profile) {
    return NextResponse.json({ error: "Invalid market data" }, { status: 400 });
  }

  // Get current preferences
  const { data: profile } = await supabase.from("users").select("preferences").eq("id", user.id).single();
  const currentPrefs = (profile?.preferences as Record<string, any>) ?? {};
  const currentMarkets = currentPrefs.markets ?? { markets: [] };

  // Generate market_id if not provided
  const marketId = market.id ?? `${market.city.toLowerCase().replace(/\s+/g, "_")}_${market.state.toLowerCase()}`;

  // Build the user market object
  const userMarket = {
    id: marketId,
    city: market.city,
    state: market.state,
    submarkets: market.submarkets ?? [],
    profile: market.profile,
    custom_notes: market.custom_notes ?? "",
    is_primary: market.is_primary ?? currentMarkets.markets.length === 0,
    created_at: market.created_at ?? new Date().toISOString(),
    updated_at: new Date().toISOString(),
  };

  // Update or add
  const existingIndex = currentMarkets.markets.findIndex((m: any) => m.id === marketId);
  let newMarkets;
  if (existingIndex >= 0) {
    newMarkets = [...currentMarkets.markets];
    newMarkets[existingIndex] = userMarket;
  } else {
    newMarkets = [...currentMarkets.markets, userMarket];
  }

  // If this market is primary, unset other primaries
  if (userMarket.is_primary) {
    newMarkets = newMarkets.map((m: any) => m.id === marketId ? m : { ...m, is_primary: false });
  }

  const newPrefs = {
    ...currentPrefs,
    markets: {
      primary_market_id: userMarket.is_primary ? marketId : currentMarkets.primary_market_id ?? marketId,
      markets: newMarkets,
    },
  };

  const { error } = await supabase.from("users").update({ preferences: newPrefs as any }).eq("id", user.id);
  if (error) return NextResponse.json({ error: error.message }, { status: 500 });

  return NextResponse.json({ success: true, market: userMarket });
}
