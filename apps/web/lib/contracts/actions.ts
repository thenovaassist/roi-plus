import { createClient } from "@/lib/supabase/client";

export async function createContractDocument(input: {
  organization_id: string;
  user_id: string;
  deal_id?: string;
  template_id: string;
  title: string;
  field_values: Record<string, unknown>;
  attached_addenda?: string[];
}) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("contract_documents")
    .insert(input as any)
    .select()
    .single();
  if (error) throw error;
  return data;
}

export async function updateContractDocument(
  id: string,
  updates: Record<string, unknown>
) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("contract_documents")
    .update(updates as any)
    .eq("id", id)
    .select()
    .single();
  if (error) throw error;
  return data;
}

export async function createSignatureRequest(input: {
  contract_id: string;
  signer_name: string;
  signer_email: string;
  signer_phone?: string;
  signer_role: string;
}) {
  const token =
    crypto.randomUUID().replace(/-/g, "") + Date.now().toString(36);
  const expires = new Date(Date.now() + 7 * 24 * 60 * 60 * 1000); // 7 days

  const supabase = createClient();
  const { data, error } = await supabase
    .from("contract_signatures")
    .insert({
      ...input,
      signing_token: token,
      token_expires_at: expires.toISOString(),
    } as any)
    .select()
    .single();
  if (error) throw error;
  return data;
}

export async function sendForSignature(
  contractId: string,
  signers: {
    name: string;
    email: string;
    phone?: string;
    role: string;
  }[]
) {
  const supabase = createClient();

  // Update contract status
  await supabase
    .from("contract_documents")
    .update({ status: "sent" } as any)
    .eq("id", contractId);

  // Create signature requests
  const results = [];
  for (const signer of signers) {
    const sig = await createSignatureRequest({
      contract_id: contractId,
      signer_name: signer.name,
      signer_email: signer.email,
      signer_phone: signer.phone,
      signer_role: signer.role,
    });
    results.push(sig);
  }

  return results;
}

export async function recordSignature(
  signatureId: string,
  updates: {
    signature_image_url: string;
    initials_image_url?: string;
    ip_address: string;
    user_agent: string;
  }
) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("contract_signatures")
    .update({
      ...updates,
      status: "signed",
      signed_at: new Date().toISOString(),
    } as any)
    .eq("id", signatureId)
    .select()
    .single();
  if (error) throw error;

  // Check if all signers have signed
  const { data: allSigs } = await supabase
    .from("contract_signatures")
    .select("status")
    .eq("contract_id", data.contract_id);
  const allSigned = allSigs?.every((s) => s.status === "signed");

  if (allSigned) {
    await supabase
      .from("contract_documents")
      .update({ status: "executed" } as any)
      .eq("id", data.contract_id);
  } else {
    await supabase
      .from("contract_documents")
      .update({ status: "partially_signed" } as any)
      .eq("id", data.contract_id);
  }

  return data;
}

export async function logAuditEvent(input: {
  contract_id: string;
  signer_id?: string;
  action: string;
  ip_address?: string;
  user_agent?: string;
  metadata?: Record<string, unknown>;
}) {
  const supabase = createClient();
  await supabase.from("contract_audit_log").insert(input as any);
}
