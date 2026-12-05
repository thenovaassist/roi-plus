import { NextResponse } from "next/server";
import { createServerSupabaseClient, createServiceRoleClient } from "@/lib/supabase/server";
import { draftOutreachMessage } from "@/lib/prospects/outreach";

export async function POST(request: Request) {
  const supabase = await createServerSupabaseClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const { data: profile } = await supabase.from("users").select("organization_id, full_name").eq("id", user.id).single();
  if (!profile?.organization_id) return NextResponse.json({ error: "No organization" }, { status: 400 });

  const { prospect_ids } = await request.json();
  const serviceClient = createServiceRoleClient();

  let query = serviceClient.from("prospects").select("*").eq("organization_id", profile.organization_id).eq("stage", "outreach").is("drafted_message", null);

  if (prospect_ids && Array.isArray(prospect_ids)) {
    query = query.in("id", prospect_ids);
  }

  const { data: prospects } = await query.limit(20);
  if (!prospects || prospects.length === 0) {
    return NextResponse.json({ drafted: 0, message: "No prospects ready for drafting" });
  }

  let drafted = 0;
  for (const prospect of prospects) {
    const message = await draftOutreachMessage(prospect, profile.full_name ?? "Your agent");

    await serviceClient.from("prospects").update({
      drafted_message: message,
      outreach_status: "drafted",
    } as any).eq("id", prospect.id);

    await serviceClient.from("prospect_outreach").insert({
      prospect_id: prospect.id,
      direction: "outbound",
      channel: "text",
      content: message,
      status: "drafted",
    } as any);

    drafted++;
  }

  return NextResponse.json({ drafted, message: `Drafted ${drafted} outreach messages` });
}
