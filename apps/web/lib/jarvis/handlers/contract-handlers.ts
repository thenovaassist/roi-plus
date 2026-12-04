import type { ActionHandler } from "@/lib/jarvis/action-types";
import { registerAction } from "@/lib/jarvis/action-executor";
import { resolveDeal, resolveContact } from "@/lib/jarvis/deal-resolver";

const handleCreateContract: ActionHandler = async (data, context) => {
  // Extract contract details from voice
  const propertyAddress = data.property_address as string ?? data.address as string;
  const price = data.price as number ?? data.contract_price as number;
  const buyerName = data.buyer_name as string ?? data.client_name as string;

  if (!propertyAddress && !data.deal_search) {
    return { success: false, message: "What property is this offer for?" };
  }

  // Try to resolve deal for auto-fill
  let dealId: string | undefined;
  if (data.deal_search || propertyAddress) {
    const resolved = await resolveDeal({ deal_search: data.deal_search ?? propertyAddress }, context);
    if (resolved.found) dealId = resolved.deal_id;
  }

  // Build field values from voice data
  const fieldValues: Record<string, unknown> = {};
  if (buyerName) fieldValues.buyer_name = buyerName;
  if (propertyAddress) fieldValues.address = propertyAddress;
  if (data.city) fieldValues.city = data.city;
  if (data.state) fieldValues.state = data.state ?? "Texas";
  if (data.zip) fieldValues.zip = data.zip;
  if (price) fieldValues.total_price = price;
  if (data.earnest_money) fieldValues.earnest_amount = Number(data.earnest_money);
  if (data.option_fee) fieldValues.option_fee = Number(data.option_fee);
  if (data.option_days ?? data.option_period) fieldValues.option_days = Number(data.option_days ?? data.option_period);
  if (data.financing_type) fieldValues.financing_type = data.financing_type;
  if (data.closing_date ?? data.close_date) fieldValues.closing_date = data.closing_date ?? data.close_date;
  if (data.title_company) fieldValues.title_company = data.title_company;

  // Calculate closing date from relative days
  if (data.close_in_days) {
    const closeDate = new Date();
    closeDate.setDate(closeDate.getDate() + Number(data.close_in_days));
    fieldValues.closing_date = closeDate.toISOString().split("T")[0];
  }

  // Create draft contract
  const { data: contract, error } = await context.supabase
    .from("contract_documents")
    .insert({
      organization_id: context.organizationId,
      user_id: context.userId,
      deal_id: dealId ?? null,
      template_id: "trec_20_18",
      title: `Offer — ${propertyAddress ?? "New Contract"}`,
      field_values: fieldValues,
      status: "draft",
    } as any)
    .select()
    .single();

  if (error) return { success: false, message: `Failed to create contract: ${error.message}` };

  // Check what's missing
  const missing: string[] = [];
  if (!buyerName) missing.push("buyer name");
  if (!propertyAddress) missing.push("property address");
  if (!price) missing.push("price");
  if (!data.earnest_money) missing.push("earnest money");
  if (!data.option_fee && !data.option_days) missing.push("option details");
  if (!data.financing_type) missing.push("financing type");
  if (!fieldValues.closing_date) missing.push("closing date");

  const priceStr = price ? `$${Number(price).toLocaleString()}` : "";
  let message = `Contract draft created for ${buyerName ?? "buyer"} at ${propertyAddress ?? "property"} ${priceStr}.`;

  if (missing.length > 0) {
    message += ` Still need: ${missing.join(", ")}. Review and complete at the link.`;
  } else {
    message += ` All key fields filled. Review and send for signature.`;
  }

  return {
    success: true,
    message,
    data: { contract_id: contract.id, url: `/contracts/${contract.id}` },
  };
};

const handleGetContractStatus: ActionHandler = async (data, context) => {
  const search = (data.deal_search as string) ?? (data.property_address as string) ?? "";

  let query = context.supabase
    .from("contract_documents")
    .select("id, title, status, created_at")
    .eq("organization_id", context.organizationId)
    .order("created_at", { ascending: false })
    .limit(5);

  if (search) {
    query = query.ilike("title", `%${search}%`);
  }

  const { data: contracts } = await query;
  if (!contracts || contracts.length === 0) {
    return { success: true, message: "No contracts found. Create one by saying 'write up an offer.'" };
  }

  if (contracts.length === 1) {
    const c = contracts[0];
    const statusLabels: Record<string, string> = {
      draft: "in draft",
      sent: "sent for signature",
      partially_signed: "partially signed",
      executed: "fully executed",
      cancelled: "cancelled",
    };
    return { success: true, message: `${c.title}: ${statusLabels[c.status] ?? c.status}.`, data: { contract_id: c.id } };
  }

  const summary = contracts.map((c) => `${c.title} (${c.status})`).join(". ");
  return { success: true, message: `Found ${contracts.length} contracts: ${summary}` };
};

const handleSendForSignature: ActionHandler = async (data, context) => {
  const search = (data.deal_search as string) ?? (data.property_address as string) ?? (data.contract_search as string) ?? "";

  const { data: contracts } = await context.supabase
    .from("contract_documents")
    .select("id, title, status")
    .eq("organization_id", context.organizationId)
    .eq("status", "draft")
    .order("created_at", { ascending: false })
    .limit(5);

  if (!contracts || contracts.length === 0) {
    return { success: false, message: "No draft contracts ready to send. Create one first." };
  }

  let contract = contracts[0];
  if (search) {
    const match = contracts.find((c) => c.title.toLowerCase().includes(search.toLowerCase()));
    if (match) contract = match;
  }

  // Create a task for the agent to complete the signing flow in the UI
  await context.supabase.from("tasks").insert({
    organization_id: context.organizationId,
    user_id: context.userId,
    title: `Send "${contract.title}" for signature`,
    description: `Review the contract and add signer details at /contracts/${contract.id}`,
    source: "jarvis",
  } as any);

  return {
    success: true,
    message: `I've added a task to send "${contract.title}" for signature. Head to the Contracts section to add signer details and send the signing links.`,
    data: { contract_id: contract.id, url: `/contracts/${contract.id}` },
  };
};

export function registerContractHandlers(): void {
  registerAction("CREATE_CONTRACT", handleCreateContract);
  registerAction("GET_CONTRACT_STATUS", handleGetContractStatus);
  registerAction("SEND_FOR_SIGNATURE", handleSendForSignature);
}
