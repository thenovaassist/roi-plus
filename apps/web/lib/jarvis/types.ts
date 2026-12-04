export interface JarvisInsight {
  urgency: "critical" | "warning" | "info";
  summary: string;
  detail: string;
  entity_type?: "deal" | "contact";
  entity_id?: string;
  suggested_action?: SuggestedAction;
  expires_in_hours?: number;
}

export interface SuggestedAction {
  type: "navigate" | "complete_milestone" | "add_note" | "send_message" | "create_task";
  label: string;
  payload: Record<string, string>;
}

export interface DealContext {
  id: string;
  property_address: string;
  client_name: string;
  type: string;
  status: string;
  health_score: number;
  contract_price: number | null;
  projected_close_date: string | null;
  days_to_close: number | null;
  milestones: {
    label: string;
    status: string;
    milestone_date: string | null;
    days_until: number | null;
  }[];
  stakeholders: {
    role: string;
    name: string;
    last_activity_days_ago: number | null;
  }[];
  recent_activities: {
    type: string;
    content: string | null;
    created_at: string;
  }[];
}

export interface InsightGenerationResult {
  insights: JarvisInsight[];
  model_used: string;
  tokens_used: number;
}
