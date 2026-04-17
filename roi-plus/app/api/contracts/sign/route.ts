import { NextRequest, NextResponse } from "next/server";
import { createServiceRoleClient } from "@/lib/supabase/server";

export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const { token, signature_data_url, initials_data_url } = body;

    if (!token || !signature_data_url) {
      return NextResponse.json(
        { error: "Missing required fields: token and signature_data_url" },
        { status: 400 }
      );
    }

    const supabase = createServiceRoleClient();

    // Look up the signature request by token
    const { data: signature, error: fetchError } = await supabase
      .from("contract_signatures")
      .select("*")
      .eq("signing_token", token)
      .single();

    if (fetchError || !signature) {
      return NextResponse.json(
        { error: "Invalid signing token" },
        { status: 404 }
      );
    }

    // Check expiry
    if (new Date(signature.token_expires_at) < new Date()) {
      return NextResponse.json(
        { error: "This signing link has expired" },
        { status: 410 }
      );
    }

    // Check not already signed
    if (signature.status === "signed") {
      return NextResponse.json(
        { error: "This document has already been signed" },
        { status: 409 }
      );
    }

    const ip =
      request.headers.get("x-forwarded-for")?.split(",")[0]?.trim() ??
      request.headers.get("x-real-ip") ??
      "unknown";
    const userAgent = request.headers.get("user-agent") ?? "unknown";

    // Record the signature
    const { error: updateError } = await supabase
      .from("contract_signatures")
      .update({
        signature_image_url: signature_data_url,
        initials_image_url: initials_data_url ?? null,
        status: "signed",
        signed_at: new Date().toISOString(),
        ip_address: ip,
        user_agent: userAgent,
      } as any)
      .eq("id", signature.id);

    if (updateError) {
      return NextResponse.json(
        { error: "Failed to record signature" },
        { status: 500 }
      );
    }

    // Check if all signers have signed to update contract status
    const { data: allSigs } = await supabase
      .from("contract_signatures")
      .select("status")
      .eq("contract_id", signature.contract_id);

    const allSigned = allSigs?.every((s) => s.status === "signed");
    const newStatus = allSigned ? "executed" : "partially_signed";

    await supabase
      .from("contract_documents")
      .update({ status: newStatus } as any)
      .eq("id", signature.contract_id);

    // Log audit event
    await supabase.from("contract_audit_log").insert({
      contract_id: signature.contract_id,
      signer_id: signature.id,
      action: "submitted",
      ip_address: ip,
      user_agent: userAgent,
      metadata: { all_signed: allSigned },
    } as any);

    return NextResponse.json({ success: true, all_signed: allSigned });
  } catch (e: any) {
    return NextResponse.json(
      { error: e.message ?? "Internal server error" },
      { status: 500 }
    );
  }
}
