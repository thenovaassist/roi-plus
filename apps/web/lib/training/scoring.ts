import { generateStructuredResponse } from "@/lib/jarvis/client";

const SCORING_PROMPT = `You are scoring a real estate agent's role-play practice session. The agent practiced a conversation with an AI playing a potential client.

SCORING CATEGORIES (each 1.0 - 5.0, half-star increments):

1. CONNECTION (rapport, empathy, tone, active listening)
2. DISCOVERY (NEPQ-style questions, understanding needs, uncovering motivation)
3. PRESENTATION (value proposition, market knowledge, specificity, confidence)
4. CLOSE (asking for commitment, handling objections, next steps)

FEEDBACK PHILOSOPHY — POSITIVE FIRST:
- "feedback_positive": Lead with 2-3 specific things they did WELL. Quote their exact words. Explain WHY it was effective. Say "you crushed" or "you nailed" — be enthusiastic.
- "feedback_improve": 1-2 refinements framed as UPGRADES, not corrections. Never say "wrong" or "bad." Always say "to go from X to 5 stars, try..." Provide an alternative script they could use.
- "feedback_encourage": End with momentum. Reference improvement. Be encouraging. "Keep going — you're ahead of most agents on this."
- "top_moments": 2-3 exact quotes from the agent that were great.

NEVER say: "You did this wrong" / "You failed" / "Poor" / "You should have" / "That was bad"
ALWAYS say: "Great foundation" / "You nailed" / "To level up" / "Most agents struggle with this — you're ahead"

RESPONSE FORMAT (JSON only):
{
  "overall_stars": 3.5,
  "connection_stars": 4.0,
  "discovery_stars": 3.0,
  "presentation_stars": 4.0,
  "close_stars": 3.0,
  "feedback_positive": "Here's what you crushed...",
  "feedback_improve": "Here's how to level up...",
  "feedback_encourage": "Keep going...",
  "top_moments": ["exact quote 1", "exact quote 2"]
}

Return ONLY valid JSON.`;

interface ScoreResult {
  overall_stars: number;
  connection_stars: number;
  discovery_stars: number;
  presentation_stars: number;
  close_stars: number;
  feedback_positive: string;
  feedback_improve: string;
  feedback_encourage: string;
  top_moments: string[];
}

export async function scoreSession(
  transcript: string,
  scenarioContext: { title: string; description: string; success_criteria: string; focus_areas: string[] }
): Promise<ScoreResult> {
  const userMessage = `SCENARIO: ${scenarioContext.title}
DESCRIPTION: ${scenarioContext.description}
SUCCESS CRITERIA: ${scenarioContext.success_criteria}
FOCUS AREAS: ${scenarioContext.focus_areas.join(", ")}

TRANSCRIPT:
${transcript}`;

  try {
    const { result } = await generateStructuredResponse<ScoreResult>(
      SCORING_PROMPT,
      userMessage,
      { model: "claude-sonnet-4-20250514", maxTokens: 1024 }
    );

    // Clamp stars to valid range
    const clamp = (v: number) => Math.round(Math.min(5, Math.max(1, v)) * 2) / 2;

    return {
      ...result,
      overall_stars: clamp(result.overall_stars),
      connection_stars: clamp(result.connection_stars),
      discovery_stars: clamp(result.discovery_stars),
      presentation_stars: clamp(result.presentation_stars),
      close_stars: clamp(result.close_stars),
    };
  } catch (error) {
    console.error("Scoring failed:", error);
    return {
      overall_stars: 3.0,
      connection_stars: 3.0,
      discovery_stars: 3.0,
      presentation_stars: 3.0,
      close_stars: 3.0,
      feedback_positive: "Great effort on this practice session! The more you practice, the sharper you get.",
      feedback_improve: "Try recording yourself and listening back — you'll catch things you want to adjust.",
      feedback_encourage: "Every session makes you better. Keep showing up!",
      top_moments: [],
    };
  }
}
