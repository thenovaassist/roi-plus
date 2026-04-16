import { NextResponse } from "next/server";
import { createServerSupabaseClient, createServiceRoleClient } from "@/lib/supabase/server";
import { getAnthropicClient } from "@/lib/jarvis/client";
import { getVoiceSystemPrompt } from "@/lib/jarvis/voice-prompts";
import { executeAction } from "@/lib/jarvis/action-executor";

export async function POST(request: Request) {
  // Authenticate
  const supabase = await createServerSupabaseClient();
  const { data: { user }, error: authError } = await supabase.auth.getUser();
  if (authError || !user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  // Get user profile
  const { data: profile } = await supabase
    .from("users")
    .select("organization_id")
    .eq("id", user.id)
    .single();

  if (!profile?.organization_id) {
    return NextResponse.json({ error: "No organization" }, { status: 400 });
  }

  // Parse request
  const { messages } = await request.json();
  if (!messages || !Array.isArray(messages)) {
    return NextResponse.json({ error: "messages array required" }, { status: 400 });
  }

  try {
    // Determine model based on user intent
    const lastUserMsg = messages[messages.length - 1]?.content?.toLowerCase() ?? "";
    const readOnlyKeywords = ["what", "how many", "status", "show", "list", "find", "search", "check", "any", "pipeline", "health"];
    const isReadOnly = readOnlyKeywords.some((kw: string) => lastUserMsg.includes(kw));
    const model = isReadOnly ? "claude-haiku-4-5-20251001" : "claude-sonnet-4-20250514";

    // Call Claude
    const anthropic = getAnthropicClient();
    const response = await anthropic.messages.create({
      model,
      max_tokens: 1024,
      system: [
        {
          type: "text" as const,
          text: getVoiceSystemPrompt(),
          cache_control: { type: "ephemeral" as const },
        },
      ],
      messages: messages.map((m: { role: string; content: string }) => ({
        role: m.role as "user" | "assistant",
        content: m.content,
      })),
    });

    const textBlock = response.content.find((b) => b.type === "text");
    if (!textBlock || textBlock.type !== "text") {
      throw new Error("No response from Claude");
    }

    // Parse JSON response
    let jsonStr = textBlock.text.trim();
    const jsonMatch = jsonStr.match(/```(?:json)?\s*([\s\S]*?)```/);
    if (jsonMatch) jsonStr = jsonMatch[1].trim();

    let parsed: { message: string; action?: { type: string; data: Record<string, unknown>; complete: boolean } | null; follow_up_needed?: boolean };
    try {
      parsed = JSON.parse(jsonStr);
    } catch {
      // If Claude didn't return valid JSON, treat the whole response as a message
      parsed = { message: textBlock.text, action: null, follow_up_needed: false };
    }

    // Execute action if present and complete
    let actionResult = null;
    if (parsed.action && parsed.action.complete && parsed.action.type !== "GENERAL_CHAT" && parsed.action.type !== "MARKET_QUESTION") {
      const serviceClient = createServiceRoleClient();
      actionResult = await executeAction(
        parsed.action.type,
        parsed.action.data,
        {
          userId: user.id,
          organizationId: profile.organization_id,
          supabase: serviceClient,
        }
      );

      // If action succeeded, append confirmation to message
      if (actionResult.success && actionResult.follow_up) {
        parsed.message += " " + actionResult.follow_up;
      }
    }

    return NextResponse.json({
      message: parsed.message,
      action: parsed.action ?? null,
      action_result: actionResult,
      follow_up_needed: parsed.follow_up_needed ?? false,
    });
  } catch (error) {
    console.error("Jarvis chat error:", error);
    return NextResponse.json(
      { message: "Sorry, I ran into a problem. Try again.", error: error instanceof Error ? error.message : "Unknown error" },
      { status: 500 }
    );
  }
}
