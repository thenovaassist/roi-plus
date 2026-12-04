import { generateStructuredResponse } from "@/lib/jarvis/client";

const SCORING_PROMPT = `You are a real estate prospect scoring engine. Score each prospect 0-100 based on their likelihood of selling their home.

SCORING SIGNALS AND WEIGHTS:
- High equity (70%+): +25 — equity = motivation to sell and cash out
- Long ownership (10+ years): +15 — sitting on appreciation, possible life change
- Expired listing (last 90 days): +30 — already tried to sell, highly motivated
- FSBO: +20 — wants to sell, needs professional help
- Pre-foreclosure: +25 — distressed, urgent motivation
- Absentee owner: +15 — not living there, burden property
- Vacant property: +10 — carrying costs with no use
- Property value in typical range ($150K-$500K): +10 — mainstream market

For each prospect, return:
{
  "id": "prospect id",
  "score": 0-100,
  "summary": "1-2 sentence AI summary of why this prospect is worth pursuing (or not)"
}

Return a JSON array. Only use data provided — never invent signals.
Return ONLY valid JSON.`;

interface ProspectForScoring {
  id: string;
  owner_first_name: string;
  owner_last_name: string | null;
  property_address: string;
  estimated_value: number | null;
  equity_percent: number | null;
  ownership_years: number | null;
  source: string;
  motivation_signals: string[];
}

interface ScoredProspect {
  id: string;
  score: number;
  summary: string;
}

export async function scoreProspects(
  prospects: ProspectForScoring[]
): Promise<ScoredProspect[]> {
  if (prospects.length === 0) return [];

  // Batch in groups of 20 to stay within token limits
  const batchSize = 20;
  const results: ScoredProspect[] = [];

  for (let i = 0; i < prospects.length; i += batchSize) {
    const batch = prospects.slice(i, i + batchSize);

    try {
      const { result } = await generateStructuredResponse<ScoredProspect[]>(
        SCORING_PROMPT,
        JSON.stringify(batch),
        { model: "claude-haiku-4-5-20251001", maxTokens: 1024 }
      );
      results.push(...result);
    } catch (error) {
      console.error("Scoring batch failed:", error);
      // Fallback: assign basic scores based on signals
      for (const p of batch) {
        let score = 10;
        if (p.source === "expired") score += 30;
        if (p.source === "fsbo") score += 20;
        if (p.source === "pre_foreclosure") score += 25;
        if ((p.equity_percent ?? 0) > 70) score += 25;
        if ((p.ownership_years ?? 0) > 10) score += 15;
        if (p.motivation_signals.includes("absentee")) score += 15;
        results.push({ id: p.id, score: Math.min(score, 100), summary: "Scored by signal analysis (AI unavailable)" });
      }
    }
  }

  return results;
}
