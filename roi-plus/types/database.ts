export type Json =
  | string
  | number
  | boolean
  | null
  | { [key: string]: Json | undefined }
  | Json[];

export interface Database {
  public: {
    Tables: {
      users: {
        Relationships: [];
        Row: {
          id: string;
          email: string;
          full_name: string | null;
          phone: string | null;
          avatar_url: string | null;
          organization_id: string | null;
          role: "agent" | "team_lead" | "admin";
          timezone: string;
          preferences: Json | null;
          subscription_tier: "pro" | "team" | "elite";
          jarvis_style: Json | null;
          created_at: string;
          updated_at: string;
        };
        Insert: {
          id?: string;
          email: string;
          full_name?: string | null;
          phone?: string | null;
          avatar_url?: string | null;
          organization_id?: string | null;
          role?: "agent" | "team_lead" | "admin";
          timezone?: string;
          preferences?: Json | null;
          subscription_tier?: "pro" | "team" | "elite";
          jarvis_style?: Json | null;
          created_at?: string;
          updated_at?: string;
        };
        Update: {
          id?: string;
          email?: string;
          full_name?: string | null;
          phone?: string | null;
          avatar_url?: string | null;
          organization_id?: string | null;
          role?: "agent" | "team_lead" | "admin";
          timezone?: string;
          preferences?: Json | null;
          subscription_tier?: "pro" | "team" | "elite";
          jarvis_style?: Json | null;
          updated_at?: string;
        };
      };
      organizations: {
        Relationships: [];
        Row: {
          id: string;
          name: string;
          branding: Json | null;
          owner_id: string;
          plan: string;
          seat_count: number;
          created_at: string;
          updated_at: string;
        };
        Insert: {
          id?: string;
          name: string;
          branding?: Json | null;
          owner_id: string;
          plan?: string;
          seat_count?: number;
          created_at?: string;
          updated_at?: string;
        };
        Update: {
          name?: string;
          branding?: Json | null;
          owner_id?: string;
          plan?: string;
          seat_count?: number;
          updated_at?: string;
        };
      };
      contacts: {
        Relationships: [];
        Row: {
          id: string;
          organization_id: string;
          first_name: string;
          last_name: string | null;
          email: string | null;
          phone: string | null;
          type: "lead" | "client" | "past_client" | "sphere" | "vendor";
          source:
            | "zillow"
            | "realtor"
            | "sphere"
            | "referral"
            | "fsbo"
            | "expired"
            | "manual"
            | "other"
            | null;
          lead_score: number | null;
          stage:
            | "new"
            | "hot"
            | "warm"
            | "nurture"
            | "archive"
            | "client"
            | "past_client";
          tags: string[];
          ai_summary: string | null;
          last_contacted_at: string | null;
          next_follow_up_at: string | null;
          external_crm_id: string | null;
          external_crm_source: string | null;
          metadata: Json | null;
          created_at: string;
          updated_at: string;
        };
        Insert: {
          id?: string;
          organization_id: string;
          first_name: string;
          last_name?: string | null;
          email?: string | null;
          phone?: string | null;
          type?: "lead" | "client" | "past_client" | "sphere" | "vendor";
          source?:
            | "zillow"
            | "realtor"
            | "sphere"
            | "referral"
            | "fsbo"
            | "expired"
            | "manual"
            | "other"
            | null;
          lead_score?: number | null;
          stage?:
            | "new"
            | "hot"
            | "warm"
            | "nurture"
            | "archive"
            | "client"
            | "past_client";
          tags?: string[];
          ai_summary?: string | null;
          last_contacted_at?: string | null;
          next_follow_up_at?: string | null;
          external_crm_id?: string | null;
          external_crm_source?: string | null;
          metadata?: Json | null;
          created_at?: string;
          updated_at?: string;
        };
        Update: {
          organization_id?: string;
          first_name?: string;
          last_name?: string | null;
          email?: string | null;
          phone?: string | null;
          type?: "lead" | "client" | "past_client" | "sphere" | "vendor";
          source?:
            | "zillow"
            | "realtor"
            | "sphere"
            | "referral"
            | "fsbo"
            | "expired"
            | "manual"
            | "other"
            | null;
          lead_score?: number | null;
          stage?:
            | "new"
            | "hot"
            | "warm"
            | "nurture"
            | "archive"
            | "client"
            | "past_client";
          tags?: string[];
          ai_summary?: string | null;
          last_contacted_at?: string | null;
          next_follow_up_at?: string | null;
          external_crm_id?: string | null;
          external_crm_source?: string | null;
          metadata?: Json | null;
          updated_at?: string;
        };
      };
      deals: {
        Relationships: [];
        Row: {
          id: string;
          organization_id: string;
          agent_id: string;
          type: "buyer" | "seller" | "dual";
          status: "active" | "pending" | "closed" | "fallen_through" | "archived";
          property_address: string;
          city: string | null;
          state: string | null;
          zip: string | null;
          contract_price: number | null;
          earnest_money: number | null;
          option_fee: number | null;
          contract_date: string | null;
          projected_close_date: string | null;
          actual_close_date: string | null;
          health_score: number | null;
          client_contact_id: string | null;
          client_portal_slug: string | null;
          parsed_contract_data: Json | null;
          created_at: string;
          updated_at: string;
        };
        Insert: {
          id?: string;
          organization_id: string;
          agent_id: string;
          type?: "buyer" | "seller" | "dual";
          status?: "active" | "pending" | "closed" | "fallen_through" | "archived";
          property_address: string;
          city?: string | null;
          state?: string | null;
          zip?: string | null;
          contract_price?: number | null;
          earnest_money?: number | null;
          option_fee?: number | null;
          contract_date?: string | null;
          projected_close_date?: string | null;
          actual_close_date?: string | null;
          health_score?: number | null;
          client_contact_id?: string | null;
          client_portal_slug?: string | null;
          parsed_contract_data?: Json | null;
          created_at?: string;
          updated_at?: string;
        };
        Update: {
          organization_id?: string;
          agent_id?: string;
          type?: "buyer" | "seller" | "dual";
          status?: "active" | "pending" | "closed" | "fallen_through" | "archived";
          property_address?: string;
          city?: string | null;
          state?: string | null;
          zip?: string | null;
          contract_price?: number | null;
          earnest_money?: number | null;
          option_fee?: number | null;
          contract_date?: string | null;
          projected_close_date?: string | null;
          actual_close_date?: string | null;
          health_score?: number | null;
          client_contact_id?: string | null;
          client_portal_slug?: string | null;
          parsed_contract_data?: Json | null;
          updated_at?: string;
        };
      };
      deal_milestones: {
        Relationships: [];
        Row: {
          id: string;
          deal_id: string;
          name: string;
          label: string;
          milestone_date: string | null;
          completed_at: string | null;
          status: "upcoming" | "complete" | "overdue" | "at_risk";
          calendar_synced: boolean;
          calendar_event_id: string | null;
          reminder_config: Json | null;
          notes: string | null;
          is_custom: boolean;
          sort_order: number;
          created_at: string;
          updated_at: string;
        };
        Insert: {
          id?: string;
          deal_id: string;
          name: string;
          label: string;
          milestone_date?: string | null;
          completed_at?: string | null;
          status?: "upcoming" | "complete" | "overdue" | "at_risk";
          calendar_synced?: boolean;
          calendar_event_id?: string | null;
          reminder_config?: Json | null;
          notes?: string | null;
          is_custom?: boolean;
          sort_order?: number;
          created_at?: string;
          updated_at?: string;
        };
        Update: {
          deal_id?: string;
          name?: string;
          label?: string;
          milestone_date?: string | null;
          completed_at?: string | null;
          status?: "upcoming" | "complete" | "overdue" | "at_risk";
          calendar_synced?: boolean;
          calendar_event_id?: string | null;
          reminder_config?: Json | null;
          notes?: string | null;
          is_custom?: boolean;
          sort_order?: number;
          updated_at?: string;
        };
      };
      deal_stakeholders: {
        Relationships: [];
        Row: {
          id: string;
          deal_id: string;
          role:
            | "buyer"
            | "seller"
            | "buyer_agent"
            | "seller_agent"
            | "lender"
            | "title"
            | "inspector"
            | "appraiser"
            | "attorney"
            | "other";
          name: string;
          email: string | null;
          phone: string | null;
          company: string | null;
          last_activity_at: string | null;
          created_at: string;
        };
        Insert: {
          id?: string;
          deal_id: string;
          role:
            | "buyer"
            | "seller"
            | "buyer_agent"
            | "seller_agent"
            | "lender"
            | "title"
            | "inspector"
            | "appraiser"
            | "attorney"
            | "other";
          name: string;
          email?: string | null;
          phone?: string | null;
          company?: string | null;
          last_activity_at?: string | null;
          created_at?: string;
        };
        Update: {
          deal_id?: string;
          role?:
            | "buyer"
            | "seller"
            | "buyer_agent"
            | "seller_agent"
            | "lender"
            | "title"
            | "inspector"
            | "appraiser"
            | "attorney"
            | "other";
          name?: string;
          email?: string | null;
          phone?: string | null;
          company?: string | null;
          last_activity_at?: string | null;
        };
      };
      activities: {
        Relationships: [];
        Row: {
          id: string;
          organization_id: string;
          entity_type: "deal" | "contact";
          entity_id: string;
          activity_type:
            | "note"
            | "email"
            | "text"
            | "call"
            | "milestone_update"
            | "jarvis_alert"
            | "document_upload"
            | "status_change";
          content: string | null;
          author_type: "user" | "jarvis" | "system";
          author_id: string | null;
          created_at: string;
        };
        Insert: {
          id?: string;
          organization_id: string;
          entity_type: "deal" | "contact";
          entity_id: string;
          activity_type:
            | "note"
            | "email"
            | "text"
            | "call"
            | "milestone_update"
            | "jarvis_alert"
            | "document_upload"
            | "status_change";
          content?: string | null;
          author_type?: "user" | "jarvis" | "system";
          author_id?: string | null;
          created_at?: string;
        };
        Update: {
          organization_id?: string;
          entity_type?: "deal" | "contact";
          entity_id?: string;
          activity_type?:
            | "note"
            | "email"
            | "text"
            | "call"
            | "milestone_update"
            | "jarvis_alert"
            | "document_upload"
            | "status_change";
          content?: string | null;
          author_type?: "user" | "jarvis" | "system";
          author_id?: string | null;
        };
      };
      tasks: {
        Relationships: [];
        Row: {
          id: string;
          organization_id: string;
          user_id: string;
          title: string;
          description: string | null;
          source: "manual" | "jarvis" | "workflow";
          related_entity_type: string | null;
          related_entity_id: string | null;
          status: "pending" | "completed" | "dismissed";
          due_date: string | null;
          completed_at: string | null;
          created_at: string;
        };
        Insert: {
          id?: string;
          organization_id: string;
          user_id: string;
          title: string;
          description?: string | null;
          source?: "manual" | "jarvis" | "workflow";
          related_entity_type?: string | null;
          related_entity_id?: string | null;
          status?: "pending" | "completed" | "dismissed";
          due_date?: string | null;
          completed_at?: string | null;
          created_at?: string;
        };
        Update: {
          organization_id?: string;
          user_id?: string;
          title?: string;
          description?: string | null;
          source?: "manual" | "jarvis" | "workflow";
          related_entity_type?: string | null;
          related_entity_id?: string | null;
          status?: "pending" | "completed" | "dismissed";
          due_date?: string | null;
          completed_at?: string | null;
        };
      };
      /* Phase 3+ stub tables */
      jarvis_insights: {
        Relationships: [];
        Row: {
          id: string;
          organization_id: string;
          user_id: string;
          entity_type: string | null;
          entity_id: string | null;
          urgency: "critical" | "warning" | "info";
          summary: string;
          detail: string | null;
          suggested_action: Json | null;
          status: "active" | "dismissed" | "acted_on";
          expires_at: string | null;
          created_at: string;
        };
        Insert: {
          id?: string;
          organization_id: string;
          user_id: string;
          entity_type?: string | null;
          entity_id?: string | null;
          urgency?: "critical" | "warning" | "info";
          summary: string;
          detail?: string | null;
          suggested_action?: Json | null;
          status?: "active" | "dismissed" | "acted_on";
          expires_at?: string | null;
          created_at?: string;
        };
        Update: {
          organization_id?: string;
          user_id?: string;
          entity_type?: string | null;
          entity_id?: string | null;
          urgency?: "critical" | "warning" | "info";
          summary?: string;
          detail?: string | null;
          suggested_action?: Json | null;
          status?: "active" | "dismissed" | "acted_on";
          expires_at?: string | null;
        };
      };
      workflows: {
        Relationships: [];
        Row: Record<string, unknown>;
        Insert: Record<string, unknown>;
        Update: Record<string, unknown>;
      };
      workflow_runs: {
        Relationships: [];
        Row: Record<string, unknown>;
        Insert: Record<string, unknown>;
        Update: Record<string, unknown>;
      };
      message_queue: {
        Relationships: [];
        Row: Record<string, unknown>;
        Insert: Record<string, unknown>;
        Update: Record<string, unknown>;
      };
      integrations: {
        Relationships: [];
        Row: Record<string, unknown>;
        Insert: Record<string, unknown>;
        Update: Record<string, unknown>;
      };
      sync_log: {
        Relationships: [];
        Row: Record<string, unknown>;
        Insert: Record<string, unknown>;
        Update: Record<string, unknown>;
      };
      emails: {
        Relationships: [];
        Row: Record<string, unknown>;
        Insert: Record<string, unknown>;
        Update: Record<string, unknown>;
      };
    };
    Views: {};
    Functions: {};
    Enums: {};
  };
}
