import { createClient } from "@/lib/supabase/client";
import { getMilestoneTemplates } from "@/lib/deals/milestones";
import type { CreateDealInput, UpdateDealInput, CreateMilestoneInput, UpdateMilestoneInput, CreateStakeholderInput } from "@/lib/deals/schemas";

function generateSlug(): string {
  return Math.random().toString(36).substring(2, 10) + Date.now().toString(36);
}

export async function createDeal(input: CreateDealInput, agentId: string, organizationId: string) {
  const supabase = createClient();

  // Auto-create a contact if client name is provided
  let clientContactId: string | undefined;
  if (input.client_first_name) {
    const { data: contact, error: contactError } = await supabase
      .from("contacts")
      .insert({
        organization_id: organizationId,
        first_name: input.client_first_name,
        last_name: input.client_last_name || null,
        type: "client",
        stage: "client",
        source: "manual",
      })
      .select()
      .single();
    if (contactError) throw contactError;
    clientContactId = contact.id;
  }

  const { client_first_name, client_last_name, ...dealInput } = input;

  const { data: deal, error: dealError } = await supabase
    .from("deals")
    .insert({
      ...dealInput,
      client_contact_id: clientContactId,
      agent_id: agentId,
      organization_id: organizationId,
      client_portal_slug: generateSlug(),
    })
    .select()
    .single();
  if (dealError) throw dealError;

  const templates = getMilestoneTemplates(input.type);
  const milestones = templates.map((t) => ({
    deal_id: deal.id,
    name: t.name,
    label: t.label,
    sort_order: t.sort_order,
    is_custom: false,
  }));
  if (milestones.length > 0) {
    const { error: milestoneError } = await supabase.from("deal_milestones").insert(milestones);
    if (milestoneError) throw milestoneError;
  }

  await supabase.from("activities").insert({
    organization_id: organizationId,
    entity_type: "deal",
    entity_id: deal.id,
    activity_type: "status_change",
    content: `Deal created for ${input.property_address}`,
    author_type: "system",
  });

  return deal;
}

export async function updateDeal(id: string, input: UpdateDealInput) {
  const supabase = createClient();
  const { data, error } = await supabase.from("deals").update(input).eq("id", id).select().single();
  if (error) throw error;
  return data;
}

export async function deleteDeal(id: string) {
  const supabase = createClient();
  const { error } = await supabase.from("deals").delete().eq("id", id);
  if (error) throw error;
}

export async function createMilestone(dealId: string, input: CreateMilestoneInput) {
  const supabase = createClient();
  const { data, error } = await supabase.from("deal_milestones").insert({ deal_id: dealId, ...input }).select().single();
  if (error) throw error;
  return data;
}

export async function updateMilestone(id: string, input: UpdateMilestoneInput) {
  const supabase = createClient();
  const { data, error } = await supabase.from("deal_milestones").update(input).eq("id", id).select().single();
  if (error) throw error;
  return data;
}

export async function completeMilestone(id: string) {
  return updateMilestone(id, { status: "complete", completed_at: new Date().toISOString() });
}

export async function deleteMilestone(id: string) {
  const supabase = createClient();
  const { error } = await supabase.from("deal_milestones").delete().eq("id", id);
  if (error) throw error;
}

export async function createStakeholder(dealId: string, input: CreateStakeholderInput) {
  const supabase = createClient();
  const { data, error } = await supabase.from("deal_stakeholders").insert({ deal_id: dealId, ...input }).select().single();
  if (error) throw error;
  return data;
}

export async function deleteStakeholder(id: string) {
  const supabase = createClient();
  const { error } = await supabase.from("deal_stakeholders").delete().eq("id", id);
  if (error) throw error;
}

export async function addActivityNote(organizationId: string, entityType: "deal" | "contact", entityId: string, content: string, authorId: string) {
  const supabase = createClient();
  const { data, error } = await supabase.from("activities").insert({
    organization_id: organizationId,
    entity_type: entityType,
    entity_id: entityId,
    activity_type: "note",
    content,
    author_type: "user",
    author_id: authorId,
  }).select().single();
  if (error) throw error;
  return data;
}
