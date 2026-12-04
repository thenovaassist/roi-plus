import { NextResponse } from "next/server";
import { createServerSupabaseClient, createServiceRoleClient } from "@/lib/supabase/server";
import { sendProspectOutreach } from "@/lib/prospects/outreach";

export async function POST(request: Request) {
  const supabase = await createServerSupabaseClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const { data: profile } = await supabase.from("users").select("organization_id").eq("id", user.id).single();
  if (!profile?.organization_id) return NextResponse.json({ error: "No organization" }, { status: 400 });

  const { prospect_id } = await request.json();
  const serviceClient = createServiceRoleClient();

  // Get prospect
  const { data: prospect } = await serviceClient.from("prospects").select("*").eq("id", prospect_id).single();
  if (!prospect) return NextResponse.json({ error: "Prospect not found" }, { status: 404 });
  if (!prospect.owner_phone) return NextResponse.json({ error: "Prospect has no phone number" }, { status: 400 });
  if (!prospect.drafted_message) return NextResponse.json({ error: "No drafted message" }, { status: 400 });

  // Send via Twilio
  const result = await sendProspectOutreach(profile.organization_id, prospect.owner_phone, prospect.drafted_message);

  if (result.success) {
    // Update prospect
    await serviceClient.from("prospects").update({
      outreach_status: "sent",
      outreach_count: (prospect.outreach_count ?? 0) + 1,
      last_outreach_at: new Date().toISOString(),
    } as any).eq("id", prospect_id);

    // Update outreach log
    await serviceClient.from("prospect_outreach").update({
      status: "sent",
      sent_at: new Date().toISOString(),
    } as any).eq("prospect_id", prospect_id).eq("status", "drafted").order("created_at", { ascending: false }).limit(1);

    return NextResponse.json({ success: true, message: `Message sent to ${prospect.owner_first_name}` });
  }

  // Twilio not connected — create task fallback
  if (result.message.includes("not connected")) {
    await serviceClient.from("tasks").insert({
      organization_id: profile.organization_id,
      user_id: user.id,
      title: `Text ${prospect.owner_first_name}: ${prospect.drafted_message?.substring(0, 50)}...`,
      description: `To: ${prospect.owner_phone}\nMessage: ${prospect.drafted_message}`,
      source: "jarvis",
    } as any);

    return NextResponse.json({ success: true, message: "Twilio not connected. Added to tasks instead." });
  }

  return NextResponse.json({ success: false, message: result.message }, { status: 400 });
}
