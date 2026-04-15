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
    };
    Views: {};
    Functions: {};
    Enums: {};
  };
}
