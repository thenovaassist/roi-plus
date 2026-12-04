import type { ActionHandler } from "@/lib/jarvis/action-types";
import { resolveContact } from "@/lib/jarvis/deal-resolver";
import { registerAction } from "@/lib/jarvis/action-executor";

const handleCreateContact: ActionHandler = async (data, context) => {
  const firstName = data.first_name as string ?? data.name as string;
  if (!firstName) return { success: false, message: "What's the contact's name?" };

  const insertData: Record<string, unknown> = {
    organization_id: context.organizationId,
    first_name: firstName,
    last_name: (data.last_name as string) ?? null,
    email: (data.email as string) ?? null,
    phone: (data.phone as string) ?? null,
    type: (data.type as string) ?? "lead",
    source: (data.source as string) ?? "manual",
    stage: (data.stage as string) ?? "new",
    tags: (data.tags as string[]) ?? [],
  };

  const { data: contact, error } = await context.supabase
    .from("contacts")
    .insert(insertData as any)
    .select()
    .single();

  if (error) return { success: false, message: `Failed to create contact: ${error.message}` };

  const details = [data.phone, data.email, data.source].filter(Boolean).join(", ");
  return { success: true, message: `Contact created: ${firstName}${data.last_name ? ` ${data.last_name}` : ""}${details ? ` — ${details}` : ""}.`, data: { contact_id: contact.id } };
};

const handleSearchContacts: ActionHandler = async (data, context) => {
  const query = (data.query as string) ?? (data.name as string) ?? "";
  const stageFilter = data.stage as string;

  let dbQuery = context.supabase
    .from("contacts")
    .select("id, first_name, last_name, phone, email, stage, type")
    .eq("organization_id", context.organizationId)
    .limit(10);

  if (stageFilter && stageFilter !== "all") {
    dbQuery = dbQuery.eq("stage", stageFilter as any);
  }
  if (query) {
    dbQuery = dbQuery.or(`first_name.ilike.%${query}%,last_name.ilike.%${query}%`);
  }

  const { data: contacts } = await dbQuery;
  if (!contacts || contacts.length === 0) return { success: true, message: "No contacts found matching that." };

  const summary = contacts.map((c) => `${c.first_name} ${c.last_name ?? ""} (${c.stage})`).join(", ");
  return { success: true, message: `Found ${contacts.length}: ${summary}`, data: { contacts } };
};

const handleUpdateContact: ActionHandler = async (data, context) => {
  const resolved = await resolveContact(data, context);
  if (!resolved.found) {
    if (resolved.matches && resolved.matches.length > 1) {
      return { success: false, message: `Multiple contacts: ${resolved.matches.map((m) => m.name).join(", ")}. Which one?` };
    }
    return { success: false, message: "I couldn't find that contact." };
  }

  const updates: Record<string, unknown> = {};
  if (data.stage) updates.stage = data.stage;
  if (data.type) updates.type = data.type;
  if (data.phone) updates.phone = data.phone;
  if (data.email) updates.email = data.email;
  if (data.tags) updates.tags = data.tags;
  if (data.last_contacted_at) updates.last_contacted_at = data.last_contacted_at;

  if (Object.keys(updates).length === 0) return { success: false, message: "What would you like to update?" };

  await context.supabase.from("contacts").update(updates as any).eq("id", resolved.contact_id);
  return { success: true, message: `Updated ${resolved.name}.`, data: { contact_id: resolved.contact_id } };
};

const handleGetContactInfo: ActionHandler = async (data, context) => {
  const resolved = await resolveContact(data, context);
  if (!resolved.found) return { success: false, message: "I couldn't find that contact." };

  const { data: contact } = await context.supabase.from("contacts").select("*").eq("id", resolved.contact_id).single();
  if (!contact) return { success: false, message: "Contact not found." };

  const info = [`${contact.first_name} ${contact.last_name ?? ""}`.trim()];
  if (contact.phone) info.push(`phone: ${contact.phone}`);
  if (contact.email) info.push(`email: ${contact.email}`);
  info.push(`stage: ${contact.stage}`);
  if (contact.type) info.push(`type: ${contact.type}`);

  return { success: true, message: info.join(", "), data: { contact_id: contact.id } };
};

const handleLogContactActivity: ActionHandler = async (data, context) => {
  const resolved = await resolveContact(data, context);
  if (!resolved.found) return { success: false, message: "I couldn't find that contact." };

  const content = data.content as string;
  const activityType = (data.activity_type as string) ?? "note";
  if (!content) return { success: false, message: "What should I log?" };

  await context.supabase.from("activities").insert({
    organization_id: context.organizationId,
    entity_type: "contact" as const,
    entity_id: resolved.contact_id,
    activity_type: activityType as "note" | "email" | "text" | "call",
    content,
    author_type: "user" as const,
    author_id: context.userId,
  } as any);

  // Update last_contacted_at
  await context.supabase.from("contacts").update({ last_contacted_at: new Date().toISOString() }).eq("id", resolved.contact_id);

  return { success: true, message: `Logged on ${resolved.name}: ${content}`, data: { contact_id: resolved.contact_id } };
};

export function registerContactHandlers(): void {
  registerAction("CREATE_CONTACT", handleCreateContact);
  registerAction("SEARCH_CONTACTS", handleSearchContacts);
  registerAction("UPDATE_CONTACT", handleUpdateContact);
  registerAction("GET_CONTACT_INFO", handleGetContactInfo);
  registerAction("LOG_CONTACT_ACTIVITY", handleLogContactActivity);
}
