# Market Profile System — Design Spec

**Date:** 2026-04-15
**Status:** Approved
**Author:** Brainstorming session — Claude + Chato

---

## 1. Overview

Self-generating market knowledge for any US real estate market. During onboarding, agents enter their primary market and submarkets. Claude generates a comprehensive market profile (median prices, neighborhoods, buyer types, talking points) using its training knowledge. The profile is stored in user preferences and injected as context into every Jarvis conversation, content generation, and AI feature.

This replaces the hardcoded `el-paso-market.md` knowledge base file with a dynamic system that scales to every US market without us writing custom docs per city.

---

## 2. Problem It Solves

The current knowledge base has a hardcoded `07-el-paso-market.md` file. This worked for testing in El Paso, but doesn't scale:

- Onboarding agents in Phoenix, Dallas, Tampa, Vegas, etc. would require writing 50+ city docs
- Markets change — fixed docs become stale
- Hyper-local agents need submarket-level detail (Northeast El Paso vs. Westside)
- Multi-market agents (e.g., El Paso + Las Cruces) need separate profiles

Solution: Generate market profiles on demand using Claude. Same code works for every market.

---

## 3. Onboarding Flow

After signup, before the agent reaches the dashboard, they go through a 3-step market setup:

### Step 1: Primary Market
- Single text input: "Where do you primarily work?"
- Autocomplete suggestions (city + state) — uses a static city list or geocoding API
- Example entries: "El Paso, TX", "Phoenix, AZ", "Dallas-Fort Worth, TX"
- Required field

### Step 2: Submarkets (optional)
- "Which areas do you specialize in?"
- Multi-select tags or free-text input
- Examples: "Northeast", "Westside", "Coronado area", "Far East"
- Or skip with "I work the entire metro"

### Step 3: Generate
- Loading screen: "Jarvis is learning your market..."
- Claude generates the profile in 5-10 seconds via Sonnet
- Stored in `users.preferences.markets` JSONB
- Confirmation screen with profile preview
- "Looks good" → proceeds to dashboard
- "Let me edit" → goes to Settings → Markets

---

## 4. Generated Profile Structure

For "El Paso, TX" with submarkets ["Northeast", "Westside"], Claude returns:

```typescript
interface MarketProfile {
  city: string;
  state: string;
  metro_area?: string;
  market_overview: string; // 1-2 sentence summary
  median_price: number;
  median_price_per_sqft: number;
  average_dom: number; // days on market
  appreciation_yoy: number; // year over year %
  buyer_profiles: string[]; // ["Military families", "First-time buyers", etc.]
  submarkets: SubmarketProfile[];
  common_features: string[]; // ["Refrigerated air", "Pools", "Stucco exterior"]
  talking_points: {
    buyers: string;
    sellers: string;
    investors: string;
    [audience: string]: string; // extensible (military, relocators, etc.)
  };
  generated_at: string; // ISO timestamp
  model: string; // "claude-sonnet-4"
}

interface SubmarketProfile {
  name: string;
  character: string;
  price_range: string;
  key_areas: string[];
  schools: string;
  selling_points: string;
}
```

---

## 5. How Jarvis Uses It

The market profile is injected as context into:

**Voice conversations:**
- When agent asks market questions → Jarvis pulls from their profile
- "What's the average price in my area?" → reads `median_price`
- "Are there any military buyers?" → references `buyer_profiles`

**Content generation:**
- Listing Studio descriptions reference local features ("desert landscaping", "mountain views")
- Email campaigns use the talking points appropriate to audience
- Property descriptions match the price-range tone

**Prospecting:**
- Suggests neighborhoods to target based on submarkets
- Adapts outreach scripts to local market characteristics

**Role-Play:**
- AI characters reference the agent's actual market (Fort Bliss for El Paso, Camelback for Phoenix)
- Scenarios feel authentic to their location

**Implementation:** Wherever Jarvis builds a Claude API request, prepend the user's market profile as system context. Token cost is minimal (~200-300 tokens per request, cached via prompt caching).

---

## 6. Settings → Markets Page

URL: `/settings/markets`

Agent can:
- View their primary market profile
- Edit any field (override what Claude got wrong)
- Add custom notes ("Solar panels are huge here — every listing should mention them")
- Regenerate the profile (if their focus shifts)
- Add additional markets (multi-market agents)
- Mark which market is "primary"

UI sections per market:
1. **Overview** — city, state, summary
2. **Stats** — median price, DOM, appreciation (editable)
3. **Buyer Profiles** — common buyer types (editable list)
4. **Submarkets** — neighborhoods/areas with details (editable cards)
5. **Talking Points** — for buyers, sellers, investors (editable text)
6. **Custom Notes** — agent's own additions

---

## 7. Data Storage

Extends existing `users.preferences` JSONB column. No new database table.

```typescript
// users.preferences structure
{
  branding: { /* existing branding fields from Listing Studio */ },
  markets: {
    primary_market_id: "el_paso_tx",
    markets: [
      {
        id: "el_paso_tx",
        city: "El Paso",
        state: "TX",
        submarkets: ["northeast", "westside"],
        profile: { /* MarketProfile JSON */ },
        custom_notes: "Focus on military buyers, VA loans, quick close",
        is_primary: true,
        created_at: "2026-04-15T12:00:00Z",
        updated_at: "2026-04-15T12:00:00Z"
      }
    ]
  }
}
```

---

## 8. API Endpoints

### POST /api/markets/generate
Generates a market profile for a given city.

**Request:**
```json
{
  "city": "Phoenix",
  "state": "AZ",
  "submarkets": ["Scottsdale", "Chandler", "Tempe"]
}
```

**Response:**
```json
{
  "profile": { /* full MarketProfile object */ }
}
```

**Implementation:**
- Claude Sonnet call with a comprehensive system prompt
- Returns structured JSON
- Cost: ~$0.005 per generation
- Cached on the user's preferences (one-time generation, then cached)

### POST /api/markets/save
Saves or updates a market profile in user preferences.

**Request:**
```json
{
  "market_id": "el_paso_tx",
  "city": "El Paso",
  "state": "TX",
  "submarkets": ["northeast", "westside"],
  "profile": { /* MarketProfile */ },
  "custom_notes": "...",
  "is_primary": true
}
```

### POST /api/markets/regenerate
Regenerates a market profile (e.g., agent expanded their focus).

### DELETE /api/markets/[market_id]
Removes a market from the agent's profile.

---

## 9. Onboarding Implementation

The agent already lands on the dashboard after signup. We need to add a check:

1. After successful signup, check `users.preferences.markets`
2. If empty → redirect to `/onboarding/markets` (new page)
3. After completing market setup → redirect to dashboard
4. Markets are required for full Jarvis functionality

For existing users (without a market profile), show a banner on the dashboard: "Complete your market setup so Jarvis can give you personalized insights" → links to `/settings/markets`.

---

## 10. Claude Generation Prompt

```
You are a real estate market expert generating a comprehensive market profile for an agent in [CITY], [STATE].

Generate a JSON object matching this exact structure:
{
  "city": string,
  "state": string,
  "metro_area": string,
  "market_overview": "2-3 sentence summary of the market",
  "median_price": number (estimated current median home price),
  "median_price_per_sqft": number,
  "average_dom": number (days on market),
  "appreciation_yoy": number (annual appreciation %),
  "buyer_profiles": [array of common buyer types],
  "submarkets": [array of submarket profiles for: SUBMARKETS],
  "common_features": [array of features common in this market],
  "talking_points": {
    "buyers": "value proposition for buyers in this market",
    "sellers": "value proposition for sellers",
    "investors": "value proposition for investors"
  }
}

Use your knowledge of the [CITY] market. Be specific about neighborhoods, price ranges, and local characteristics. If the market has unique features (military base, university, tourism, retirement community, tech hub), highlight them.

Return ONLY valid JSON.
```

---

## 11. Migration: Remove Hardcoded El Paso Doc

The existing `roi-plus/knowledge-base/07-el-paso-market.md` becomes obsolete. Action:
- Keep it temporarily as a reference template for the prompt
- Eventually remove from the knowledge base uploaded to ElevenLabs
- The market profile is now stored per-user, not in the global Jarvis knowledge base

---

## 12. What Ships Now vs. Later

### Ships Now
- Onboarding market setup flow (3 steps)
- Claude-powered market profile generation
- Storage in `users.preferences.markets`
- Settings → Markets page (view, edit, add, delete)
- Market profile injected into Jarvis chat context
- Banner for existing users without profiles

### Ships Later
- Real data API integration (ATTOM/RentCast for current stats)
- Market trend tracking (price changes over time)
- Competitive analysis ("compare your market to neighboring cities")
- Multi-market dashboards for top producers
- Market-specific role-play scenarios (auto-customize based on agent's market)
- City autocomplete with population/economic data

---

## 13. Success Criteria

1. New agent in Phoenix signs up → enters "Phoenix, AZ" + "Scottsdale" → Jarvis generates a 200+ line profile with neighborhoods, buyer types, talking points in <10 seconds
2. Agent says "Hey Jarvis, what's my median home price?" → Jarvis answers with their market's data
3. Listing Studio uses local features (e.g., "desert landscaping" for Phoenix, "mountain views" for Denver) when generating content
4. Agent can edit any field in Settings → Markets and changes persist
5. Onboarding takes <2 minutes from "Where do you work?" to "Welcome to your dashboard"
6. Same system works identically for any US city — zero hardcoded city-specific code
