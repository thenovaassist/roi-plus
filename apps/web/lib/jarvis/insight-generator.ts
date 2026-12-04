import { generateStructuredResponse } from "@/lib/jarvis/client";
import { DEAL_ANALYSIS_SYSTEM_PROMPT } from "@/lib/jarvis/prompts";
import { buildDealContexts } from "@/lib/jarvis/context-builder";
import { createServiceRoleClient } from "@/lib/supabase/server";
import type { JarvisInsight, InsightGenerationResult } from "@/lib/jarvis/types";
import type { Json } from "@/types/database";

export async function generateInsights(
  userId: string,
  organizationId: string
): Promise<InsightGenerationResult> {
  const contexts = await buildDealContexts(organizationId);

  if (contexts.length === 0) {
    return { insights: [], model_used: "none", tokens_used: 0 };
  }

  // Also check for milestones due in the next 7 days across all deals
  const upcomingMilestones = contexts.flatMap((deal) =>
    deal.milestones
      .filter((m) => m.status === "upcoming" && m.days_until !== null && m.days_until >= 0 && m.days_until <= 7)
      .map((m) => ({ ...m, deal_address: deal.property_address, deal_id: deal.id }))
  );

  const userMessage = JSON.stringify({
    deals: contexts,
    upcoming_milestones_7_days: upcomingMilestones,
    current_date: new Date().toISOString().split("T")[0],
  });

  try {
    const { result: insights, tokensUsed } = await generateStructuredResponse<JarvisInsight[]>(
      DEAL_ANALYSIS_SYSTEM_PROMPT,
      userMessage,
      { model: "claude-sonnet-4-20250514", maxTokens: 2048 }
    );

    // Save insights to database
    await saveInsights(userId, organizationId, insights);

    return {
      insights,
      model_used: "claude-sonnet-4-20250514",
      tokens_used: tokensUsed,
    };
  } catch (error) {
    console.error("Jarvis insight generation failed:", error);
    return { insights: [], model_used: "error", tokens_used: 0 };
  }
}

async function saveInsights(
  userId: string,
  organizationId: string,
  insights: JarvisInsight[]
): Promise<void> {
  if (insights.length === 0) return;

  const supabase = createServiceRoleClient();

  // Expire old active insights for this user
  await supabase
    .from("jarvis_insights")
    .update({ status: "dismissed" })
    .eq("user_id", userId)
    .eq("status", "active");

  // Insert new insights
  const rows = insights.map((insight) => ({
    organization_id: organizationId,
    user_id: userId,
    entity_type: insight.entity_type ?? null,
    entity_id: insight.entity_id ?? null,
    urgency: insight.urgency,
    summary: insight.summary,
    detail: insight.detail,
    suggested_action: (insight.suggested_action as unknown as Json) ?? null,
    status: "active" as const,
    expires_at: insight.expires_in_hours
      ? new Date(Date.now() + insight.expires_in_hours * 60 * 60 * 1000).toISOString()
      : null,
  }));

  const { error } = await supabase.from("jarvis_insights").insert(rows);
  if (error) {
    console.error("Failed to save Jarvis insights:", error);
  }
}
