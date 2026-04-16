import type { ActionHandler } from "@/lib/jarvis/action-types";
import { registerAction } from "@/lib/jarvis/action-executor";

const handleFindProspects: ActionHandler = async (data, context) => {
  // For now, create a task since data API adapters aren't connected yet
  const searchType = (data.search_type as string) ?? "general";
  const criteria = (data.criteria as string) ?? (data.zip as string) ?? "";

  await context.supabase.from("tasks").insert({
    organization_id: context.organizationId,
    user_id: context.userId,
    title: `Find prospects: ${searchType} in ${criteria}`,
    description: `Jarvis search request: ${searchType} prospects${criteria ? ` in ${criteria}` : ""}. Go to Prospects > Find to import a list or connect a data source.`,
    source: "jarvis",
  } as any);

  return {
    success: true,
    message: `I've added a task to find ${searchType} prospects${criteria ? ` in ${criteria}` : ""}. Head to the Prospects section to import a list or run a search when a data source is connected.`,
  };
};

const handleGetProspectStats: ActionHandler = async (data, context) => {
  const { data: prospects } = await context.supabase
    .from("prospects")
    .select("stage, outreach_status, prospect_score")
    .eq("organization_id", context.organizationId);

  if (!prospects || prospects.length === 0) {
    return { success: true, message: "No prospects in your pipeline yet. Go to Prospects > Find to add some." };
  }

  const total = prospects.length;
  const inOutreach = prospects.filter((p) => p.stage === "outreach").length;
  const responded = prospects.filter((p) => p.stage === "responded").length;
  const appointments = prospects.filter((p) => p.stage === "appointment").length;
  const drafted = prospects.filter((p) => p.outreach_status === "drafted").length;

  return {
    success: true,
    message: `Pipeline: ${total} total prospects. ${inOutreach} in outreach, ${drafted} with drafts ready. ${responded} responded, ${appointments} at appointment stage.`,
  };
};

const handleApproveOutreach: ActionHandler = async (data, context) => {
  const { data: queue } = await context.supabase
    .from("prospects")
    .select("id, owner_first_name")
    .eq("organization_id", context.organizationId)
    .eq("stage", "outreach")
    .eq("outreach_status", "drafted");

  if (!queue || queue.length === 0) {
    return { success: true, message: "No messages in the outreach queue to approve." };
  }

  await context.supabase
    .from("prospects")
    .update({ outreach_status: "approved" } as any)
    .eq("organization_id", context.organizationId)
    .eq("stage", "outreach")
    .eq("outreach_status", "drafted");

  return {
    success: true,
    message: `Approved outreach for ${queue.length} prospects. Messages will send via your connected channels.`,
  };
};

const handleToggleAutopilot: ActionHandler = async (data) => {
  const action = (data.action as string) ?? "status";

  if (action === "start" || action === "on") {
    return { success: true, message: "Autopilot mode is an Elite tier feature. It's coming soon — for now, use the outreach queue to approve messages manually." };
  }
  if (action === "stop" || action === "off" || action === "pause") {
    return { success: true, message: "Autopilot is not currently running." };
  }

  return { success: true, message: "Autopilot is not active. It's an upcoming Elite tier feature for fully autonomous prospecting." };
};

const handleProspectStatus: ActionHandler = async (data, context) => {
  // Quick stats on outreach performance
  const { data: outreach } = await context.supabase
    .from("prospect_outreach")
    .select("direction, status, response_intent, created_at")
    .order("created_at", { ascending: false })
    .limit(100);

  if (!outreach || outreach.length === 0) {
    return { success: true, message: "No outreach activity yet. Add prospects and approve outreach to get started." };
  }

  const sent = outreach.filter((o) => o.direction === "outbound").length;
  const received = outreach.filter((o) => o.direction === "inbound").length;
  const responseRate = sent > 0 ? Math.round((received / sent) * 100) : 0;
  const interested = outreach.filter((o) => o.response_intent === "interested").length;

  return {
    success: true,
    message: `Outreach stats: ${sent} messages sent, ${received} responses (${responseRate}% response rate). ${interested} expressed interest.`,
  };
};

export function registerProspectHandlers(): void {
  registerAction("FIND_PROSPECTS", handleFindProspects);
  registerAction("GET_PROSPECT_STATS", handleGetProspectStats);
  registerAction("APPROVE_OUTREACH", handleApproveOutreach);
  registerAction("TOGGLE_AUTOPILOT", handleToggleAutopilot);
  registerAction("PROSPECT_STATUS", handleProspectStatus);
}
