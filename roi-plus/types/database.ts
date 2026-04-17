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
      contract_templates: {
        Relationships: [];
        Row: {
          id: string;
          title: string;
          trec_number: string | null;
          category: "contract" | "addendum" | "notice";
          version: string;
          sections: Json;
          default_values: Json;
          auto_attach_rules: Json;
          sort_order: number;
          is_active: boolean;
          created_at: string;
        };
        Insert: {
          id: string;
          title: string;
          trec_number?: string | null;
          category: "contract" | "addendum" | "notice";
          version?: string;
          sections?: Json;
          default_values?: Json;
          auto_attach_rules?: Json;
          sort_order?: number;
          is_active?: boolean;
          created_at?: string;
        };
        Update: {
          title?: string;
          trec_number?: string | null;
          category?: "contract" | "addendum" | "notice";
          version?: string;
          sections?: Json;
          default_values?: Json;
          auto_attach_rules?: Json;
          sort_order?: number;
          is_active?: boolean;
        };
      };
      contract_documents: {
        Relationships: [];
        Row: {
          id: string;
          organization_id: string;
          user_id: string;
          deal_id: string | null;
          template_id: string;
          title: string;
          status:
            | "draft"
            | "sent"
            | "partially_signed"
            | "executed"
            | "cancelled"
            | "expired";
          field_values: Json;
          attached_addenda: string[];
          created_at: string;
          updated_at: string;
        };
        Insert: {
          id?: string;
          organization_id: string;
          user_id: string;
          deal_id?: string | null;
          template_id: string;
          title: string;
          status?:
            | "draft"
            | "sent"
            | "partially_signed"
            | "executed"
            | "cancelled"
            | "expired";
          field_values?: Json;
          attached_addenda?: string[];
          created_at?: string;
          updated_at?: string;
        };
        Update: {
          organization_id?: string;
          user_id?: string;
          deal_id?: string | null;
          template_id?: string;
          title?: string;
          status?:
            | "draft"
            | "sent"
            | "partially_signed"
            | "executed"
            | "cancelled"
            | "expired";
          field_values?: Json;
          attached_addenda?: string[];
          updated_at?: string;
        };
      };
      contract_signatures: {
        Relationships: [];
        Row: {
          id: string;
          contract_id: string;
          signer_name: string;
          signer_email: string;
          signer_phone: string | null;
          signer_role:
            | "buyer"
            | "seller"
            | "buyer_agent"
            | "seller_agent"
            | "other";
          signing_token: string;
          token_expires_at: string;
          signature_image_url: string | null;
          initials_image_url: string | null;
          signed_at: string | null;
          ip_address: string | null;
          user_agent: string | null;
          status: "pending" | "viewed" | "signed" | "expired";
          created_at: string;
        };
        Insert: {
          id?: string;
          contract_id: string;
          signer_name: string;
          signer_email: string;
          signer_phone?: string | null;
          signer_role:
            | "buyer"
            | "seller"
            | "buyer_agent"
            | "seller_agent"
            | "other";
          signing_token: string;
          token_expires_at: string;
          signature_image_url?: string | null;
          initials_image_url?: string | null;
          signed_at?: string | null;
          ip_address?: string | null;
          user_agent?: string | null;
          status?: "pending" | "viewed" | "signed" | "expired";
          created_at?: string;
        };
        Update: {
          signer_name?: string;
          signer_email?: string;
          signer_phone?: string | null;
          signer_role?:
            | "buyer"
            | "seller"
            | "buyer_agent"
            | "seller_agent"
            | "other";
          signature_image_url?: string | null;
          initials_image_url?: string | null;
          signed_at?: string | null;
          ip_address?: string | null;
          user_agent?: string | null;
          status?: "pending" | "viewed" | "signed" | "expired";
        };
      };
      contract_audit_log: {
        Relationships: [];
        Row: {
          id: string;
          contract_id: string;
          signer_id: string | null;
          action: string;
          ip_address: string | null;
          user_agent: string | null;
          metadata: Json;
          created_at: string;
        };
        Insert: {
          id?: string;
          contract_id: string;
          signer_id?: string | null;
          action: string;
          ip_address?: string | null;
          user_agent?: string | null;
          metadata?: Json;
          created_at?: string;
        };
        Update: {
          contract_id?: string;
          signer_id?: string | null;
          action?: string;
          ip_address?: string | null;
          user_agent?: string | null;
          metadata?: Json;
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
        Row: {
          id: string;
          organization_id: string;
          user_id: string;
          provider: string;
          type: "email" | "crm" | "calendar" | "sms" | "data";
          credentials: Json | null;
          status: "connected" | "error" | "disconnected" | "syncing";
          last_sync_at: string | null;
          sync_health: "healthy" | "degraded" | "failed" | null;
          config: Json | null;
          error_detail: string | null;
          created_at: string;
          updated_at: string;
        };
        Insert: {
          id?: string;
          organization_id: string;
          user_id: string;
          provider: string;
          type: "email" | "crm" | "calendar" | "sms" | "data";
          credentials?: Json | null;
          status?: "connected" | "error" | "disconnected" | "syncing";
          last_sync_at?: string | null;
          sync_health?: "healthy" | "degraded" | "failed" | null;
          config?: Json | null;
          error_detail?: string | null;
          created_at?: string;
          updated_at?: string;
        };
        Update: {
          provider?: string;
          type?: "email" | "crm" | "calendar" | "sms" | "data";
          credentials?: Json | null;
          status?: "connected" | "error" | "disconnected" | "syncing";
          last_sync_at?: string | null;
          sync_health?: "healthy" | "degraded" | "failed" | null;
          config?: Json | null;
          error_detail?: string | null;
          updated_at?: string;
        };
      };
      sync_log: {
        Relationships: [];
        Row: {
          id: string;
          integration_id: string;
          direction: "inbound" | "outbound";
          entity_type: string;
          records_processed: number;
          records_created: number;
          records_updated: number;
          errors: number;
          started_at: string;
          completed_at: string | null;
          error_details: Json | null;
        };
        Insert: {
          id?: string;
          integration_id: string;
          direction: "inbound" | "outbound";
          entity_type: string;
          records_processed?: number;
          records_created?: number;
          records_updated?: number;
          errors?: number;
          started_at?: string;
          completed_at?: string | null;
          error_details?: Json | null;
        };
        Update: {
          records_processed?: number;
          records_created?: number;
          records_updated?: number;
          errors?: number;
          completed_at?: string | null;
          error_details?: Json | null;
        };
      };
      emails: {
        Relationships: [];
        Row: {
          id: string;
          organization_id: string;
          user_id: string;
          contact_id: string | null;
          deal_id: string | null;
          direction: "inbound" | "outbound";
          from_address: string;
          to_address: string;
          subject: string | null;
          body_preview: string | null;
          body_html: string | null;
          thread_id: string | null;
          status: "received" | "draft" | "pending_approval" | "sent" | "failed";
          source: "gmail" | "outlook" | "jarvis_draft";
          opened_at: string | null;
          created_at: string;
        };
        Insert: {
          id?: string;
          organization_id: string;
          user_id: string;
          contact_id?: string | null;
          deal_id?: string | null;
          direction: "inbound" | "outbound";
          from_address: string;
          to_address: string;
          subject?: string | null;
          body_preview?: string | null;
          body_html?: string | null;
          thread_id?: string | null;
          status?: "received" | "draft" | "pending_approval" | "sent" | "failed";
          source?: "gmail" | "outlook" | "jarvis_draft";
          opened_at?: string | null;
          created_at?: string;
        };
        Update: {
          contact_id?: string | null;
          deal_id?: string | null;
          status?: "received" | "draft" | "pending_approval" | "sent" | "failed";
          opened_at?: string | null;
        };
      };
      prospects: {
        Relationships: [];
        Row: {
          id: string;
          organization_id: string;
          agent_id: string;
          owner_first_name: string;
          owner_last_name: string | null;
          owner_phone: string | null;
          owner_email: string | null;
          property_address: string;
          city: string | null;
          state: string | null;
          zip: string | null;
          estimated_value: number | null;
          estimated_equity: number | null;
          equity_percent: number | null;
          ownership_years: number | null;
          property_type: string | null;
          bedrooms: number | null;
          bathrooms: number | null;
          sqft: number | null;
          year_built: number | null;
          last_sale_date: string | null;
          last_sale_price: number | null;
          source: "expired" | "fsbo" | "pre_foreclosure" | "equity_search" | "absentee" | "manual" | "csv";
          motivation_signals: string[];
          prospect_score: number;
          stage: "new" | "researching" | "outreach" | "responded" | "appointment" | "converting" | "archived";
          outreach_status: "pending" | "drafted" | "approved" | "sent" | "replied" | "no_response" | null;
          outreach_count: number;
          last_outreach_at: string | null;
          next_outreach_at: string | null;
          response_intent: string | null;
          drafted_message: string | null;
          ai_summary: string | null;
          raw_property_data: Json | null;
          external_data_id: string | null;
          converted_contact_id: string | null;
          converted_deal_id: string | null;
          do_not_contact: boolean;
          created_at: string;
          updated_at: string;
        };
        Insert: {
          id?: string;
          organization_id: string;
          agent_id: string;
          owner_first_name: string;
          owner_last_name?: string | null;
          owner_phone?: string | null;
          owner_email?: string | null;
          property_address: string;
          city?: string | null;
          state?: string | null;
          zip?: string | null;
          estimated_value?: number | null;
          estimated_equity?: number | null;
          equity_percent?: number | null;
          ownership_years?: number | null;
          property_type?: string | null;
          bedrooms?: number | null;
          bathrooms?: number | null;
          sqft?: number | null;
          year_built?: number | null;
          last_sale_date?: string | null;
          last_sale_price?: number | null;
          source: "expired" | "fsbo" | "pre_foreclosure" | "equity_search" | "absentee" | "manual" | "csv";
          motivation_signals?: string[];
          prospect_score?: number;
          stage?: "new" | "researching" | "outreach" | "responded" | "appointment" | "converting" | "archived";
          outreach_status?: string | null;
          outreach_count?: number;
          last_outreach_at?: string | null;
          next_outreach_at?: string | null;
          response_intent?: string | null;
          drafted_message?: string | null;
          ai_summary?: string | null;
          raw_property_data?: Json | null;
          external_data_id?: string | null;
          converted_contact_id?: string | null;
          converted_deal_id?: string | null;
          do_not_contact?: boolean;
          created_at?: string;
          updated_at?: string;
        };
        Update: {
          owner_first_name?: string;
          owner_last_name?: string | null;
          owner_phone?: string | null;
          owner_email?: string | null;
          property_address?: string;
          city?: string | null;
          state?: string | null;
          zip?: string | null;
          estimated_value?: number | null;
          estimated_equity?: number | null;
          equity_percent?: number | null;
          ownership_years?: number | null;
          property_type?: string | null;
          source?: "expired" | "fsbo" | "pre_foreclosure" | "equity_search" | "absentee" | "manual" | "csv";
          motivation_signals?: string[];
          prospect_score?: number;
          stage?: "new" | "researching" | "outreach" | "responded" | "appointment" | "converting" | "archived";
          outreach_status?: string | null;
          outreach_count?: number;
          last_outreach_at?: string | null;
          next_outreach_at?: string | null;
          response_intent?: string | null;
          drafted_message?: string | null;
          ai_summary?: string | null;
          raw_property_data?: Json | null;
          converted_contact_id?: string | null;
          converted_deal_id?: string | null;
          do_not_contact?: boolean;
          updated_at?: string;
        };
      };
      roleplay_scenarios: {
        Relationships: [];
        Row: {
          id: string;
          title: string;
          description: string;
          scenario_type: "listing" | "buyer" | "wholesaling" | "prospecting" | "difficult";
          difficulty: "beginner" | "intermediate" | "advanced";
          focus_areas: string[];
          tags: string[];
          persona_name: string;
          persona_backstory: string;
          persona_instructions: string;
          persona_gender: "male" | "female" | "neutral" | null;
          property_context: string | null;
          success_criteria: string;
          estimated_minutes: number;
          sort_order: number;
        };
        Insert: {
          id: string;
          title: string;
          description: string;
          scenario_type: "listing" | "buyer" | "wholesaling" | "prospecting" | "difficult";
          difficulty: "beginner" | "intermediate" | "advanced";
          focus_areas: string[];
          tags?: string[];
          persona_name: string;
          persona_backstory: string;
          persona_instructions: string;
          persona_gender?: "male" | "female" | "neutral" | null;
          property_context?: string | null;
          success_criteria: string;
          estimated_minutes?: number;
          sort_order?: number;
        };
        Update: {
          title?: string;
          description?: string;
          persona_instructions?: string;
          persona_gender?: "male" | "female" | "neutral" | null;
          sort_order?: number;
        };
      };
      roleplay_sessions: {
        Relationships: [];
        Row: {
          id: string;
          organization_id: string;
          user_id: string;
          scenario_id: string | null;
          scenario_title: string;
          scenario_type: string;
          difficulty: string;
          deal_id: string | null;
          overall_stars: number;
          connection_stars: number;
          discovery_stars: number;
          presentation_stars: number;
          close_stars: number;
          feedback_positive: string | null;
          feedback_improve: string | null;
          feedback_encourage: string | null;
          top_moments: string[] | null;
          transcript: string | null;
          duration_seconds: number | null;
          created_at: string;
        };
        Insert: {
          id?: string;
          organization_id: string;
          user_id: string;
          scenario_id?: string | null;
          scenario_title: string;
          scenario_type: string;
          difficulty: string;
          deal_id?: string | null;
          overall_stars?: number;
          connection_stars?: number;
          discovery_stars?: number;
          presentation_stars?: number;
          close_stars?: number;
          feedback_positive?: string | null;
          feedback_improve?: string | null;
          feedback_encourage?: string | null;
          top_moments?: string[] | null;
          transcript?: string | null;
          duration_seconds?: number | null;
          created_at?: string;
        };
        Update: {
          overall_stars?: number;
          connection_stars?: number;
          discovery_stars?: number;
          presentation_stars?: number;
          close_stars?: number;
          feedback_positive?: string | null;
          feedback_improve?: string | null;
          feedback_encourage?: string | null;
          top_moments?: string[] | null;
          transcript?: string | null;
          duration_seconds?: number | null;
        };
      };
      prospect_outreach: {
        Relationships: [];
        Row: {
          id: string;
          prospect_id: string;
          direction: "outbound" | "inbound";
          channel: "text" | "email" | "call";
          content: string;
          status: "drafted" | "approved" | "sent" | "delivered" | "failed" | "received";
          response_intent: string | null;
          sent_at: string | null;
          created_at: string;
        };
        Insert: {
          id?: string;
          prospect_id: string;
          direction: "outbound" | "inbound";
          channel: "text" | "email" | "call";
          content: string;
          status?: "drafted" | "approved" | "sent" | "delivered" | "failed" | "received";
          response_intent?: string | null;
          sent_at?: string | null;
          created_at?: string;
        };
        Update: {
          status?: "drafted" | "approved" | "sent" | "delivered" | "failed" | "received";
          response_intent?: string | null;
          sent_at?: string | null;
        };
      };
      listing_content: {
        Relationships: [];
        Row: {
          id: string;
          organization_id: string;
          user_id: string;
          deal_id: string | null;
          property_address: string;
          property_data: Json;
          mls_description: string | null;
          instagram_caption: string | null;
          facebook_post: string | null;
          tiktok_script: string | null;
          email_campaign: string | null;
          flyer_copy: string | null;
          followup_sequence: string | null;
          tour_script: string | null;
          created_at: string;
          updated_at: string;
        };
        Insert: {
          id?: string;
          organization_id: string;
          user_id: string;
          deal_id?: string | null;
          property_address: string;
          property_data: Json;
          mls_description?: string | null;
          instagram_caption?: string | null;
          facebook_post?: string | null;
          tiktok_script?: string | null;
          email_campaign?: string | null;
          flyer_copy?: string | null;
          followup_sequence?: string | null;
          tour_script?: string | null;
          created_at?: string;
          updated_at?: string;
        };
        Update: {
          property_data?: Json;
          mls_description?: string | null;
          instagram_caption?: string | null;
          facebook_post?: string | null;
          tiktok_script?: string | null;
          email_campaign?: string | null;
          flyer_copy?: string | null;
          followup_sequence?: string | null;
          tour_script?: string | null;
          updated_at?: string;
        };
      };
    };
    Views: {};
    Functions: {};
    Enums: {};
  };
}
