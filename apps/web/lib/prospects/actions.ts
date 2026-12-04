import { createClient } from "@/lib/supabase/client";
import type { CreateProspectInput, UpdateProspectInput } from "@/lib/prospects/schemas";

export async function createProspect(
  input: CreateProspectInput,
  agentId: string,
  organizationId: string
) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("prospects")
    .insert({
      organization_id: organizationId,
      agent_id: agentId,
      ...input,
      owner_email: input.owner_email || null,
    } as any)
    .select()
    .single();
  if (error) throw error;
  return data;
}

export async function updateProspect(id: string, input: UpdateProspectInput) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("prospects")
    .update(input as any)
    .eq("id", id)
    .select()
    .single();
  if (error) throw error;
  return data;
}

export async function moveProspectStage(id: string, stage: string) {
  return updateProspect(id, { stage: stage as any });
}

export async function archiveProspect(id: string) {
  return updateProspect(id, { stage: "archived" as any });
}

export async function convertProspectToContact(
  prospectId: string,
  organizationId: string
) {
  const supabase = createClient();

  // Get prospect
  const { data: prospect } = await supabase
    .from("prospects")
    .select("*")
    .eq("id", prospectId)
    .single();

  if (!prospect) throw new Error("Prospect not found");

  // Create contact from prospect
  const { data: contact, error: contactError } = await supabase
    .from("contacts")
    .insert({
      organization_id: organizationId,
      first_name: prospect.owner_first_name,
      last_name: prospect.owner_last_name,
      email: prospect.owner_email,
      phone: prospect.owner_phone,
      type: "lead",
      source: prospect.source === "expired" ? "expired" : prospect.source === "fsbo" ? "fsbo" : "manual",
      stage: "hot",
      tags: prospect.motivation_signals ?? [],
      ai_summary: prospect.ai_summary,
    } as any)
    .select()
    .single();

  if (contactError) throw contactError;

  // Link prospect to contact
  await supabase
    .from("prospects")
    .update({
      stage: "converting",
      converted_contact_id: contact.id,
    } as any)
    .eq("id", prospectId);

  return contact;
}

export async function approveOutreach(prospectId: string) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("prospects")
    .update({ outreach_status: "approved" } as any)
    .eq("id", prospectId)
    .select()
    .single();
  if (error) throw error;
  return data;
}

export async function bulkImportProspects(
  prospects: CreateProspectInput[],
  agentId: string,
  organizationId: string
) {
  const supabase = createClient();
  const rows = prospects.map((p) => ({
    organization_id: organizationId,
    agent_id: agentId,
    ...p,
    owner_email: p.owner_email || null,
  }));

  const batchSize = 50;
  let created = 0;

  for (let i = 0; i < rows.length; i += batchSize) {
    const batch = rows.slice(i, i + batchSize);
    const { error } = await supabase.from("prospects").insert(batch as any);
    if (!error) created += batch.length;
  }

  return { created, total: rows.length };
}
