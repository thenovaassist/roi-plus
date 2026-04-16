import type { ActionHandler } from "@/lib/jarvis/action-types";
import { registerAction } from "@/lib/jarvis/action-executor";

const handleMarketQuestion: ActionHandler = async (data) => {
  // For now, return a message indicating this is a knowledge-based answer
  // Claude will answer these directly in the conversation — no database action
  return {
    success: true,
    message: data.answer as string ?? "I'll answer that based on what I know about the market.",
  };
};

const handleGeneralChat: ActionHandler = async (data) => {
  return {
    success: true,
    message: data.response as string ?? "Got it.",
  };
};

export function registerGeneralHandlers(): void {
  registerAction("MARKET_QUESTION", handleMarketQuestion);
  registerAction("GENERAL_CHAT", handleGeneralChat);
}
