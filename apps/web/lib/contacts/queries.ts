import { createClient } from "@/lib/supabase/client";
import type { Database } from "@/types/database";

type ContactStage = Database["public"]["Tables"]["contacts"]["Row"]["stage"];
type ContactSource = Database["public"]["Tables"]["contacts"]["Row"]["source"];

export async function fetchContacts(filters?: { stage?: string; source?: string; search?: string }) {
  const supabase = createClient();

  let query = supabase
    .from("contacts")
    .select("*")
    .order("created_at", { ascending: false });

  if (filters?.stage && filters.stage !== "all") {
    query = query.eq("stage", filters.stage as ContactStage);
  }
  if (filters?.source) {
    query = query.eq("source", filters.source as NonNullable<ContactSource>);
  }
  if (filters?.search) {
    query = query.or(`first_name.ilike.%${filters.search}%,last_name.ilike.%${filters.search}%,email.ilike.%${filters.search}%`);
  }

  const { data, error } = await query.limit(100);
  if (error) throw error;
  return data;
}

export async function fetchContact(id: string) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("contacts")
    .select("*")
    .eq("id", id)
    .single();
  if (error) throw error;
  return data;
}
