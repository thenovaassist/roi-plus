import { NextResponse } from "next/server";
import { createServerSupabaseClient } from "@/lib/supabase/server";
import { sendSMS } from "@/lib/messaging/twilio";

export async function POST(request: Request) {
  const supabase = await createServerSupabaseClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const { data: profile } = await supabase
    .from("users")
    .select("organization_id")
    .eq("id", user.id)
    .single();

  if (!profile?.organization_id) {
    return NextResponse.json({ error: "No organization" }, { status: 400 });
  }

  const { to, body } = await request.json();
  if (!to || !body) {
    return NextResponse.json({ error: "to and body are required" }, { status: 400 });
  }

  const result = await sendSMS(profile.organization_id, to, body);

  return NextResponse.json(result, { status: result.success ? 200 : 400 });
}
