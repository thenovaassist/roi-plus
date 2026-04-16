import { createClient } from "@/lib/supabase/client";

export async function createTask(input: {
  organization_id: string;
  user_id: string;
  title: string;
  description?: string | null;
  source?: "manual" | "jarvis" | "workflow";
  related_entity_type?: string | null;
  related_entity_id?: string | null;
  due_date?: string | null;
}) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("tasks")
    .insert({
      organization_id: input.organization_id,
      user_id: input.user_id,
      title: input.title,
      description: input.description ?? null,
      source: input.source ?? "manual",
      related_entity_type: input.related_entity_type ?? null,
      related_entity_id: input.related_entity_id ?? null,
      due_date: input.due_date ?? null,
      status: "pending",
    })
    .select()
    .single();
  if (error) throw error;
  return data;
}

export async function completeTask(id: string) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("tasks")
    .update({ status: "completed", completed_at: new Date().toISOString() })
    .eq("id", id)
    .select()
    .single();
  if (error) throw error;
  return data;
}

export async function dismissTask(id: string) {
  const supabase = createClient();
  const { data, error } = await supabase
    .from("tasks")
    .update({ status: "dismissed" })
    .eq("id", id)
    .select()
    .single();
  if (error) throw error;
  return data;
}
