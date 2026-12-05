import type { ActionHandler, ActionContext, ActionResult } from "@/lib/roy/action-types";
import { registerMessagingHandlers } from "@/lib/roy/handlers/messaging-handlers";
import { registerProspectHandlers } from "@/lib/roy/handlers/prospect-handlers";

const actionRegistry: Record<string, ActionHandler> = {};

export function registerAction(name: string, handler: ActionHandler): void {
  actionRegistry[name] = handler;
}

export function getRegisteredActions(): string[] {
  return Object.keys(actionRegistry);
}

export async function executeAction(
  actionType: string,
  data: Record<string, unknown>,
  context: ActionContext
): Promise<ActionResult> {
  const handler = actionRegistry[actionType];

  if (!handler) {
    return {
      success: false,
      message: `Unknown action: ${actionType}. I can help with: ${Object.keys(actionRegistry).join(", ")}`,
    };
  }

  try {
    return await handler(data, context);
  } catch (error) {
    console.error(`Action ${actionType} failed:`, error);
    return {
      success: false,
      message: `Sorry, that action failed: ${error instanceof Error ? error.message : "Unknown error"}`,
    };
  }
}

import { registerTrainingHandlers } from "@/lib/roy/handlers/training-handlers";
import { registerListingHandlers } from "@/lib/roy/handlers/listing-handlers";

registerMessagingHandlers();
registerProspectHandlers();
registerTrainingHandlers();
registerListingHandlers();

import { registerContractHandlers } from "@/lib/roy/handlers/contract-handlers";
registerContractHandlers();

import { registerMlsHandlers } from "@/lib/roy/handlers/mls-handlers";
registerMlsHandlers();

import { registerCmaHandlers } from "@/lib/roy/handlers/cma-handlers";
registerCmaHandlers();
