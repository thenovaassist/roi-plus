import type { ActionHandler, ActionResult } from "@/lib/jarvis/action-types";
import { resolveDeal } from "@/lib/jarvis/deal-resolver";
import { registerAction } from "@/lib/jarvis/action-executor";

const handleCreateDeal: ActionHandler = async (data, context) => {
  const clientFirstName = data.client_first_name as string;
  if (!clientFirstName) return { success: false, message: "I need the client's name to create a deal." };

  const address = data.property_address as string;
  if (!address) return { success: false, message: "I need the property address to create a deal." };

  // Create contact first
  const { data: contact, error: contactError } = await context.supabase
    .from("contacts")
    .insert({
      organization_id: context.organizationId,
      first_name: clientFirstName,
      last_name: (data.client_last_name as string) ?? null,
      type: "client",
      stage: "client",
      source: "manual",
    } as any)
    .select()
    .single();

  if (contactError) return { success: false, message: `Failed to create contact: ${contactError.message}` };

  // Create the deal
  const dealType = (data.type as "buyer" | "seller" | "dual") ?? "buyer";
  const { data: deal, error: dealError } = await context.supabase
    .from("deals")
    .insert({
      organization_id: context.organizationId,
      agent_id: context.userId,
      type: dealType,
      property_address: address,
      city: (data.city as string) ?? null,
      state: (data.state as string) ?? null,
      zip: (data.zip as string) ?? null,
      contract_price: data.contract_price ? Number(data.contract_price) : null,
      projected_close_date: (data.projected_close_date as string) ?? null,
      contract_date: (data.contract_date as string) ?? null,
      client_contact_id: contact.id,
      client_portal_slug: Math.random().toString(36).substring(2, 10) + Date.now().toString(36),
    } as any)
    .select()
    .single();

  if (dealError) return { success: false, message: `Failed to create deal: ${dealError.message}` };

  // Create milestone templates
  const { getMilestoneTemplates } = await import("@/lib/deals/milestones");
  const templates = getMilestoneTemplates(dealType);
  if (templates.length > 0) {
    await context.supabase.from("deal_milestones").insert(
      templates.map((t) => ({ deal_id: deal.id, name: t.name, label: t.label, sort_order: t.sort_order, is_custom: false }))
    );
  }

  // Log activity
  await context.supabase.from("activities").insert({
    organization_id: context.organizationId,
    entity_type: "deal",
    entity_id: deal.id,
    activity_type: "status_change",
    content: `Deal created for ${clientFirstName} at ${address}`,
    author_type: "jarvis",
    author_id: context.userId,
  } as any);

  const price = data.contract_price ? ` at $${Number(data.contract_price).toLocaleString()}` : "";
  return {
    success: true,
    message: `Deal created! ${clientFirstName}, ${dealType}, ${address}${price}. ${templates.length} milestones set up.`,
    data: { deal_id: deal.id },
  };
};

const handleUpdateDeal: ActionHandler = async (data, context) => {
  const resolved = await resolveDeal(data, context);
  if (!resolved.found) {
    if ("ambiguous" in resolved && resolved.ambiguous) {
      return { success: false, message: `I found multiple deals: ${resolved.matches.map((m) => m.property_address).join(", ")}. Which one?` };
    }
    return { success: false, message: "I couldn't find that deal. Can you be more specific?" };
  }

  const updates: Record<string, unknown> = {};
  if (data.contract_price) updates.contract_price = Number(data.contract_price);
  if (data.projected_close_date) updates.projected_close_date = data.projected_close_date;
  if (data.contract_date) updates.contract_date = data.contract_date;
  if (data.status) updates.status = data.status;
  if (data.city) updates.city = data.city;
  if (data.state) updates.state = data.state;
  if (data.zip) updates.zip = data.zip;

  if (Object.keys(updates).length === 0) {
    return { success: false, message: "What would you like to update on this deal?" };
  }

  const { error } = await context.supabase.from("deals").update(updates as any).eq("id", resolved.deal_id);
  if (error) return { success: false, message: `Update failed: ${error.message}` };

  return { success: true, message: `Updated ${resolved.property_address}.`, data: { deal_id: resolved.deal_id } };
};

const handleGetDealStatus: ActionHandler = async (data, context) => {
  const resolved = await resolveDeal(data, context);
  if (!resolved.found) {
    if ("ambiguous" in resolved && resolved.ambiguous) {
      return { success: false, message: `I found multiple deals: ${resolved.matches.map((m) => m.property_address).join(", ")}. Which one?` };
    }
    return { success: false, message: "I couldn't find that deal." };
  }

  const { data: deal } = await context.supabase.from("deals").select("*").eq("id", resolved.deal_id).single();
  if (!deal) return { success: false, message: "Deal not found." };

  const { data: milestones } = await context.supabase
    .from("deal_milestones").select("label, status, milestone_date")
    .eq("deal_id", deal.id).order("sort_order", { ascending: true });

  const complete = milestones?.filter((m) => m.status === "complete").length ?? 0;
  const total = milestones?.length ?? 0;
  const overdue = milestones?.filter((m) => m.status === "overdue").length ?? 0;
  const nextUp = milestones?.find((m) => m.status === "upcoming" && m.milestone_date);
  const price = deal.contract_price ? `$${Number(deal.contract_price).toLocaleString()}` : "no price set";

  let statusMsg = `${deal.property_address}: ${deal.status}, health ${deal.health_score ?? 100}, ${price}. ${complete}/${total} milestones done.`;
  if (overdue > 0) statusMsg += ` ${overdue} overdue!`;
  if (nextUp) statusMsg += ` Next: ${nextUp.label} on ${nextUp.milestone_date}.`;

  return { success: true, message: statusMsg, data: { deal_id: deal.id } };
};

const handleSearchDeals: ActionHandler = async (data, context) => {
  const query = (data.query as string) ?? "";
  const statusFilter = data.status as string;

  let dbQuery = context.supabase
    .from("deals")
    .select("id, property_address, status, health_score, contract_price")
    .eq("organization_id", context.organizationId)
    .order("health_score", { ascending: true })
    .limit(10);

  if (statusFilter && statusFilter !== "all") {
    dbQuery = dbQuery.eq("status", statusFilter as any);
  }
  if (query) {
    dbQuery = dbQuery.ilike("property_address", `%${query}%`);
  }

  const { data: deals } = await dbQuery;
  if (!deals || deals.length === 0) return { success: true, message: "No deals found matching that." };

  const summary = deals.map((d) => `${d.property_address} (${d.status}, health ${d.health_score})`).join(". ");
  return { success: true, message: `Found ${deals.length} deals. ${summary}`, data: { deals } };
};

const handleCompleteMilestone: ActionHandler = async (data, context) => {
  const resolved = await resolveDeal(data, context);
  if (!resolved.found) {
    if ("ambiguous" in resolved && resolved.ambiguous) {
      return { success: false, message: `Multiple deals found: ${resolved.matches.map((m) => m.property_address).join(", ")}. Which one?` };
    }
    return { success: false, message: "I couldn't find that deal." };
  }

  const milestoneSearch = ((data.milestone_name as string) ?? (data.milestone_label as string) ?? "").toLowerCase();
  if (!milestoneSearch) return { success: false, message: "Which milestone should I complete?" };

  const { data: milestones } = await context.supabase
    .from("deal_milestones").select("id, label, status")
    .eq("deal_id", resolved.deal_id)
    .eq("status", "upcoming");

  const match = milestones?.find((m) => m.label.toLowerCase().includes(milestoneSearch));
  if (!match) return { success: false, message: `Couldn't find an upcoming milestone matching "${milestoneSearch}" on ${resolved.property_address}.` };

  await context.supabase.from("deal_milestones").update({ status: "complete", completed_at: new Date().toISOString() }).eq("id", match.id);

  return { success: true, message: `Done — ${match.label} marked complete on ${resolved.property_address}.`, data: { deal_id: resolved.deal_id } };
};

const handleAddMilestone: ActionHandler = async (data, context) => {
  const resolved = await resolveDeal(data, context);
  if (!resolved.found) {
    if ("ambiguous" in resolved && resolved.ambiguous) {
      return { success: false, message: `Multiple deals found. Which one?` };
    }
    return { success: false, message: "I couldn't find that deal." };
  }

  const label = data.label as string;
  if (!label) return { success: false, message: "What should this milestone be called?" };

  await context.supabase.from("deal_milestones").insert({
    deal_id: resolved.deal_id,
    name: label.toLowerCase().replace(/\s+/g, "_"),
    label,
    milestone_date: (data.milestone_date as string) ?? null,
    notes: (data.notes as string) ?? null,
    is_custom: true,
    sort_order: 99,
  });

  const dateMsg = data.milestone_date ? ` for ${data.milestone_date}` : "";
  return { success: true, message: `Added "${label}"${dateMsg} to ${resolved.property_address}.`, data: { deal_id: resolved.deal_id } };
};

const handleSetMilestoneDate: ActionHandler = async (data, context) => {
  const resolved = await resolveDeal(data, context);
  if (!resolved.found) return { success: false, message: "I couldn't find that deal." };

  const milestoneSearch = ((data.milestone_name as string) ?? (data.milestone_label as string) ?? "").toLowerCase();
  const date = data.date as string ?? data.milestone_date as string;
  if (!milestoneSearch) return { success: false, message: "Which milestone?" };
  if (!date) return { success: false, message: "What date?" };

  const { data: milestones } = await context.supabase
    .from("deal_milestones").select("id, label")
    .eq("deal_id", resolved.deal_id);

  const match = milestones?.find((m) => m.label.toLowerCase().includes(milestoneSearch));
  if (!match) return { success: false, message: `Couldn't find milestone "${milestoneSearch}".` };

  await context.supabase.from("deal_milestones").update({ milestone_date: date } as any).eq("id", match.id);

  return { success: true, message: `Set ${match.label} to ${date} on ${resolved.property_address}.` };
};

const handleAddStakeholder: ActionHandler = async (data, context) => {
  const resolved = await resolveDeal(data, context);
  if (!resolved.found) return { success: false, message: "I couldn't find that deal." };

  const name = data.name as string;
  const role = (data.role as string) ?? "other";
  if (!name) return { success: false, message: "What's the stakeholder's name?" };

  await context.supabase.from("deal_stakeholders").insert({
    deal_id: resolved.deal_id,
    role,
    name,
    email: (data.email as string) ?? null,
    phone: (data.phone as string) ?? null,
    company: (data.company as string) ?? null,
  } as any);

  return { success: true, message: `Added ${name} as ${role} on ${resolved.property_address}.`, data: { deal_id: resolved.deal_id } };
};

const handleAddNote: ActionHandler = async (data, context) => {
  const resolved = await resolveDeal(data, context);
  if (!resolved.found) return { success: false, message: "I couldn't find that deal." };

  const content = data.content as string;
  if (!content) return { success: false, message: "What should the note say?" };

  await context.supabase.from("activities").insert({
    organization_id: context.organizationId,
    entity_type: "deal",
    entity_id: resolved.deal_id,
    activity_type: "note",
    content,
    author_type: "user",
    author_id: context.userId,
  } as any);

  return { success: true, message: `Note added to ${resolved.property_address}.`, data: { deal_id: resolved.deal_id } };
};

const handleCloseDeal: ActionHandler = async (data, context) => {
  const resolved = await resolveDeal(data, context);
  if (!resolved.found) return { success: false, message: "I couldn't find that deal." };

  const updates: Record<string, unknown> = {
    status: "closed",
    actual_close_date: (data.actual_close_date as string) ?? new Date().toISOString().split("T")[0],
  };
  if (data.final_price) updates.contract_price = Number(data.final_price);

  await context.supabase.from("deals").update(updates as any).eq("id", resolved.deal_id);

  await context.supabase.from("activities").insert({
    organization_id: context.organizationId,
    entity_type: "deal",
    entity_id: resolved.deal_id,
    activity_type: "status_change",
    content: `Deal closed${data.final_price ? ` at $${Number(data.final_price).toLocaleString()}` : ""}`,
    author_type: "jarvis",
    author_id: context.userId,
  });

  return { success: true, message: `Congratulations! ${resolved.property_address} is closed!`, data: { deal_id: resolved.deal_id } };
};

export function registerDealHandlers(): void {
  registerAction("CREATE_DEAL", handleCreateDeal);
  registerAction("UPDATE_DEAL", handleUpdateDeal);
  registerAction("GET_DEAL_STATUS", handleGetDealStatus);
  registerAction("SEARCH_DEALS", handleSearchDeals);
  registerAction("COMPLETE_MILESTONE", handleCompleteMilestone);
  registerAction("ADD_MILESTONE", handleAddMilestone);
  registerAction("SET_MILESTONE_DATE", handleSetMilestoneDate);
  registerAction("ADD_STAKEHOLDER", handleAddStakeholder);
  registerAction("ADD_NOTE", handleAddNote);
  registerAction("CLOSE_DEAL", handleCloseDeal);
}
