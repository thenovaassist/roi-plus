import { createClient } from "@/lib/supabase/client";

export async function fetchContractTemplates() {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("contract_templates")
    .select("*")
    .eq("is_active", true)
    .order("sort_order");
  if (error) throw error;
  return data;
}

export async function fetchContractTemplate(id: string) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("contract_templates")
    .select("*")
    .eq("id", id)
    .single();
  if (error) throw error;
  return data;
}

export async function fetchContractDocuments(dealId?: string) {
  const supabase = createClient();
  let query = supabase
    .from("contract_documents")
    .select("*")
    .order("created_at", { ascending: false });
  if (dealId) query = query.eq("deal_id", dealId);
  const { data, error } = await query;
  if (error) throw error;
  return data;
}

export async function fetchContractDocument(id: string) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("contract_documents")
    .select("*")
    .eq("id", id)
    .single();
  if (error) throw error;
  return data;
}

export async function fetchContractSignatures(contractId: string) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("contract_signatures")
    .select("*")
    .eq("contract_id", contractId)
    .order("created_at");
  if (error) throw error;
  return data;
}

export async function fetchSignatureByToken(token: string) {
  // This needs service role since signing pages are public (no auth)
  const supabase = createClient();
  const { data, error } = await supabase
    .from("contract_signatures")
    .select("*, contract:contract_documents(*)")
    .eq("signing_token", token)
    .single();
  if (error) throw error;
  return data;
}
