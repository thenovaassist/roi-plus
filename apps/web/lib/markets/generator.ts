import { generateStructuredResponse } from "@/lib/jarvis/client";
import type { MarketProfile } from "./types";

const MARKET_PROMPT = `You are a real estate market expert generating a comprehensive market profile for an agent.

Use your knowledge of the city's real estate market. Be specific about neighborhoods, price ranges, demographics, and local characteristics. If the market has unique features (military base, university, tourism, retirement community, tech hub, snowbird market, college town), highlight them.

Generate a JSON object matching this exact structure:

{
  "city": string,
  "state": string,
  "metro_area": string (e.g. "Phoenix-Mesa-Chandler MSA"),
  "market_overview": "2-3 sentence summary highlighting what makes this market unique",
  "median_price": number (current median home price estimate, USD),
  "median_price_per_sqft": number,
  "average_dom": number (typical days on market),
  "appreciation_yoy": number (annual appreciation %, decimal e.g. 4.5),
  "buyer_profiles": [4-6 common buyer types — e.g. "First-time buyers", "Military families", "Snowbirds", "Tech workers", "Investors"],
  "submarkets": [array of submarket profiles for the requested submarkets, OR top 4-5 submarkets if none specified],
  "common_features": [6-8 features common in this market — e.g. "Pool" for hot climates, "Finished basement" for cold, "Mountain views", "Solar panels"],
  "talking_points": {
    "buyers": "1-2 sentence value prop for why buyers should buy here",
    "sellers": "1-2 sentence value prop for sellers in this market",
    "investors": "1-2 sentence value prop for real estate investors"
  }
}

Each submarket profile:
{
  "name": string (neighborhood/area name),
  "character": "1-2 sentence description of the area's vibe",
  "price_range": "e.g. $200K-$400K",
  "key_areas": [3-5 specific neighborhood/subdivision names],
  "schools": "Primary school district(s)",
  "selling_points": "1-2 sentences on what makes this submarket attractive"
}

Return ONLY valid JSON. No markdown, no explanation.`;

export async function generateMarketProfile(
  city: string,
  state: string,
  submarkets: string[]
): Promise<MarketProfile> {
  const userMessage = `Generate a market profile for ${city}, ${state}.${submarkets.length > 0 ? ` Focus on these submarkets: ${submarkets.join(", ")}.` : " Include the top 4-5 submarkets/neighborhoods."}`;

  const { result } = await generateStructuredResponse<MarketProfile>(
    MARKET_PROMPT,
    userMessage,
    { model: "claude-sonnet-4-20250514", maxTokens: 3000 }
  );

  return {
    ...result,
    generated_at: new Date().toISOString(),
    model: "claude-sonnet-4-20250514",
  };
}
