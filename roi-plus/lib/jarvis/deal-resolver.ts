import type { ActionContext } from "@/lib/jarvis/action-types";

interface DealSummary {
  id: string;
  property_address: string;
  client_name: string;
  status: string;
}

type ResolveResult =
  | { found: true; deal_id: string; property_address: string }
  | { found: false; ambiguous: true; matches: DealSummary[] }
  | { found: false; ambiguous: false };

export async function resolveDeal(
  data: Record<string, unknown>,
  context: ActionContext
): Promise<ResolveResult> {
  // If deal_id provided, verify it exists
  if (data.deal_id && typeof data.deal_id === "string") {
    const { data: deal } = await context.supabase
      .from("deals")
      .select("id, property_address")
      .eq("id", data.deal_id)
      .eq("organization_id", context.organizationId)
      .single();

    if (deal) {
      return { found: true, deal_id: deal.id, property_address: deal.property_address };
    }
  }

  // Search by deal_search term (address or client name)
  const searchTerm = (data.deal_search as string) ?? "";
  if (!searchTerm) {
    return { found: false, ambiguous: false };
  }

  // Search by address
  const { data: addressMatches } = await context.supabase
    .from("deals")
    .select("id, property_address, status, client_contact_id")
    .eq("organization_id", context.organizationId)
    .ilike("property_address", `%${searchTerm}%`)
    .limit(5);

  // Search by client name (join contacts)
  const { data: clientMatches } = await context.supabase
    .from("deals")
    .select("id, property_address, status, client_contact_id, client:contacts!client_contact_id(first_name, last_name)")
    .eq("organization_id", context.organizationId)
    .limit(20);

  // Filter client matches by name
  const nameMatches = (clientMatches ?? []).filter((d) => {
    const client = d.client as unknown as { first_name: string; last_name: string | null } | null;
    if (!client) return false;
    const fullName = `${client.first_name} ${client.last_name ?? ""}`.toLowerCase();
    return fullName.includes(searchTerm.toLowerCase());
  });

  // Combine and deduplicate
  const allMatches = new Map<string, DealSummary>();
  for (const deal of [...(addressMatches ?? []), ...nameMatches]) {
    if (!allMatches.has(deal.id)) {
      const client = (deal as any).client as { first_name: string; last_name: string | null } | null;
      allMatches.set(deal.id, {
        id: deal.id,
        property_address: deal.property_address,
        client_name: client ? `${client.first_name} ${client.last_name ?? ""}`.trim() : "Unknown",
        status: deal.status,
      });
    }
  }

  const matches = Array.from(allMatches.values());

  if (matches.length === 1) {
    return { found: true, deal_id: matches[0].id, property_address: matches[0].property_address };
  }

  if (matches.length > 1) {
    return { found: false, ambiguous: true, matches };
  }

  return { found: false, ambiguous: false };
}

export async function resolveContact(
  data: Record<string, unknown>,
  context: ActionContext
): Promise<{ found: true; contact_id: string; name: string } | { found: false; matches?: Array<{ id: string; name: string }> }> {
  if (data.contact_id && typeof data.contact_id === "string") {
    const { data: contact } = await context.supabase
      .from("contacts")
      .select("id, first_name, last_name")
      .eq("id", data.contact_id)
      .eq("organization_id", context.organizationId)
      .single();

    if (contact) {
      return { found: true, contact_id: contact.id, name: `${contact.first_name} ${contact.last_name ?? ""}`.trim() };
    }
  }

  const searchTerm = (data.contact_search as string) ?? (data.name as string) ?? "";
  if (!searchTerm) return { found: false };

  const { data: contacts } = await context.supabase
    .from("contacts")
    .select("id, first_name, last_name")
    .eq("organization_id", context.organizationId)
    .or(`first_name.ilike.%${searchTerm}%,last_name.ilike.%${searchTerm}%`)
    .limit(5);

  if (!contacts || contacts.length === 0) return { found: false };
  if (contacts.length === 1) {
    return { found: true, contact_id: contacts[0].id, name: `${contacts[0].first_name} ${contacts[0].last_name ?? ""}`.trim() };
  }

  return {
    found: false,
    matches: contacts.map((c) => ({ id: c.id, name: `${c.first_name} ${c.last_name ?? ""}`.trim() })),
  };
}
