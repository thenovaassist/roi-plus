import { NextResponse } from "next/server";
import { createServerSupabaseClient } from "@/lib/supabase/server";

// Fetches a short-lived signed URL from ElevenLabs for a Conv AI session.
// Using signedUrl bypasses ElevenLabs' LiveKit WebRTC infrastructure which
// has been returning 404 on /rtc/v1 — signedUrl routes direct to
// wss://api.elevenlabs.io/v1/convai/conversation.
export async function POST(request: Request) {
  const supabase = await createServerSupabaseClient();
  const {
    data: { user },
    error: authError,
  } = await supabase.auth.getUser();

  if (authError || !user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const apiKey = process.env.ELEVENLABS_API_KEY;
  if (!apiKey) {
    return NextResponse.json(
      { error: "ElevenLabs API key not configured" },
      { status: 500 },
    );
  }

  const body = await request.json().catch(() => ({}));
  const agentId: string | undefined = body.agent_id;
  if (!agentId) {
    return NextResponse.json({ error: "agent_id required" }, { status: 400 });
  }

  const url = `https://api.elevenlabs.io/v1/convai/conversation/get-signed-url?agent_id=${encodeURIComponent(agentId)}`;
  const res = await fetch(url, {
    headers: { "xi-api-key": apiKey },
    cache: "no-store",
  });

  if (!res.ok) {
    const text = await res.text();
    return NextResponse.json(
      { error: "Failed to get signed URL", detail: text },
      { status: res.status },
    );
  }

  const data = (await res.json()) as { signed_url: string };
  return NextResponse.json({ signed_url: data.signed_url });
}
