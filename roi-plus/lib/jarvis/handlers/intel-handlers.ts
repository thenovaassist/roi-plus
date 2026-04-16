import type { ActionHandler } from "@/lib/jarvis/action-types";
import { registerAction } from "@/lib/jarvis/action-executor";
import { generateInsights } from "@/lib/jarvis/insight-generator";

const handleGetPipelineStats: ActionHandler = async (data, context) => {
  const { data: deals } = await context.supabase
    .from("deals")
    .select("status, contract_price, health_score")
    .eq("organization_id", context.organizationId);

  if (!deals || deals.length === 0) return { success: true, message: "No deals in your pipeline yet." };

  const active = deals.filter((d) => d.status === "active");
  const pending = deals.filter((d) => d.status === "pending");
  const closed = deals.filter((d) => d.status === "closed");
  const totalValue = active.reduce((sum, d) => sum + (d.contract_price ?? 0), 0);
  const avgHealth = active.length > 0
    ? Math.round(active.reduce((sum, d) => sum + (d.health_score ?? 100), 0) / active.length)
    : 0;
  const atRisk = active.filter((d) => (d.health_score ?? 100) < 70).length;

  return {
    success: true,
    message: `Pipeline: ${active.length} active deals worth $${totalValue.toLocaleString()}, average health ${avgHealth}. ${pending.length} pending, ${closed.length} closed. ${atRisk > 0 ? `${atRisk} at risk.` : "All healthy."}`,
  };
};

const handleGetInsights: ActionHandler = async (data, context) => {
  const { data: insights } = await context.supabase
    .from("jarvis_insights")
    .select("urgency, summary")
    .eq("user_id", context.userId)
    .eq("status", "active")
    .order("urgency", { ascending: true })
    .limit(5);

  if (!insights || insights.length === 0) return { success: true, message: "All clear — no urgent items right now." };

  const critical = insights.filter((i) => i.urgency === "critical");
  const warnings = insights.filter((i) => i.urgency === "warning");

  let msg = "";
  if (critical.length > 0) msg += `${critical.length} critical: ${critical.map((i) => i.summary).join(". ")}. `;
  if (warnings.length > 0) msg += `${warnings.length} warnings: ${warnings.map((i) => i.summary).join(". ")}`;
  if (!msg) msg = insights.map((i) => i.summary).join(". ");

  return { success: true, message: msg.trim() };
};

const handleRunAnalysis: ActionHandler = async (data, context) => {
  const result = await generateInsights(context.userId, context.organizationId);

  if (result.insights.length === 0) return { success: true, message: "I analyzed all your deals — everything looks good. No concerns." };

  const critical = result.insights.filter((i) => i.urgency === "critical");
  const warnings = result.insights.filter((i) => i.urgency === "warning");

  let msg = `Analysis complete. Found ${result.insights.length} insights. `;
  if (critical.length > 0) msg += `${critical.length} critical: ${critical[0].summary}. `;
  if (warnings.length > 0) msg += `${warnings.length} warnings.`;

  return { success: true, message: msg.trim(), data: { insights_count: result.insights.length, tokens_used: result.tokens_used } };
};

const handleGetDealHealth: ActionHandler = async (data, context) => {
  const { data: deals } = await context.supabase
    .from("deals")
    .select("property_address, health_score, status")
    .eq("organization_id", context.organizationId)
    .eq("status", "active")
    .order("health_score", { ascending: true })
    .limit(10);

  if (!deals || deals.length === 0) return { success: true, message: "No active deals to report on." };

  const atRisk = deals.filter((d) => (d.health_score ?? 100) < 70);
  if (atRisk.length === 0) return { success: true, message: `All ${deals.length} active deals are healthy. Lowest: ${deals[0].property_address} at ${deals[0].health_score}.` };

  const riskSummary = atRisk.map((d) => `${d.property_address} (${d.health_score})`).join(", ");
  return { success: true, message: `${atRisk.length} deals at risk: ${riskSummary}. ${deals.length - atRisk.length} healthy.` };
};

export function registerIntelHandlers(): void {
  registerAction("GET_PIPELINE_STATS", handleGetPipelineStats);
  registerAction("GET_INSIGHTS", handleGetInsights);
  registerAction("RUN_ANALYSIS", handleRunAnalysis);
  registerAction("GET_DEAL_HEALTH", handleGetDealHealth);
}
