import type { SupabaseClient } from "@supabase/supabase-js";
import type { Database } from "@/types/database";

export interface ActionContext {
  userId: string;
  organizationId: string;
  supabase: SupabaseClient<Database>;
}

export interface ActionResult {
  success: boolean;
  message: string;
  data?: Record<string, unknown>;
  follow_up?: string;
}

export type ActionHandler = (
  data: Record<string, unknown>,
  context: ActionContext
) => Promise<ActionResult>;
