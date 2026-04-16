import { generateStructuredResponse } from "@/lib/jarvis/client";
import { sendSMS } from "@/lib/messaging/twilio";

const DRAFT_PROMPT = `You are a real estate agent's AI assistant. Draft a personalized prospecting text message to a homeowner who may want to sell their home.

RULES:
- Keep it under 160 characters (SMS limit)
- Be professional but warm and casual
- Reference specific details about their property or situation
- Use NEPQ-style questioning (curiosity-driven, not pushy)
- Include the agent's name
- Never say "I'm an AI" — you are texting on behalf of the agent
- End with a soft question to invite a response

RESPOND WITH ONLY THE MESSAGE TEXT — no JSON, no explanation, just the message.`;

const CLASSIFY_PROMPT = `Classify this text message response from a real estate prospect. Return a JSON object:

{
  "intent": "interested" | "price_curious" | "not_interested" | "has_agent" | "wrong_number" | "angry_stop" | "question" | "unclear",
  "should_respond": true/false,
  "suggested_response": "A brief follow-up message if should_respond is true, otherwise null"
}

Return ONLY valid JSON.`;

export async function draftOutreachMessage(
  prospect: {
    owner_first_name: string;
    property_address: string;
    source: string;
    motivation_signals: string[];
    equity_percent: number | null;
    estimated_value: number | null;
  },
  agentName: string
): Promise<string> {
  try {
    const context = `Prospect: ${prospect.owner_first_name}, Property: ${prospect.property_address}, Source: ${prospect.source}, Signals: ${prospect.motivation_signals.join(", ")}, Equity: ${prospect.equity_percent ?? "unknown"}%, Value: ${prospect.estimated_value ? `$${prospect.estimated_value.toLocaleString()}` : "unknown"}, Agent name: ${agentName}`;

    const { result } = await generateStructuredResponse<string>(
      DRAFT_PROMPT,
      context,
      { model: "claude-haiku-4-5-20251001", maxTokens: 256 }
    );

    return typeof result === "string" ? result : String(result);
  } catch {
    // Fallback template
    return `Hi ${prospect.owner_first_name}, this is ${agentName}. I help homeowners in your area understand their options. Would a free home valuation be helpful?`;
  }
}

export async function classifyResponse(
  inboundMessage: string,
  prospectContext: string
): Promise<{ intent: string; should_respond: boolean; suggested_response: string | null }> {
  try {
    const { result } = await generateStructuredResponse<{
      intent: string;
      should_respond: boolean;
      suggested_response: string | null;
    }>(
      CLASSIFY_PROMPT,
      `Prospect context: ${prospectContext}\n\nTheir response: "${inboundMessage}"`,
      { model: "claude-haiku-4-5-20251001", maxTokens: 256 }
    );
    return result;
  } catch {
    return { intent: "unclear", should_respond: false, suggested_response: null };
  }
}

export async function sendProspectOutreach(
  organizationId: string,
  phone: string,
  message: string
): Promise<{ success: boolean; message: string }> {
  return sendSMS(organizationId, phone, message);
}
