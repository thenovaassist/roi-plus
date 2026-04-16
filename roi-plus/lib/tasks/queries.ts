import { createClient } from "@/lib/supabase/client";
import type { Database } from "@/types/database";

type TaskStatus = Database["public"]["Tables"]["tasks"]["Row"]["status"];

export async function fetchTasks(filters?: { status?: string; dueDate?: string }) {
  const supabase = createClient();

  let query = supabase
    .from("tasks")
    .select("*")
    .order("due_date", { ascending: true, nullsFirst: false });

  if (filters?.status && filters.status !== "all") {
    query = query.eq("status", filters.status as TaskStatus);
  }
  if (filters?.dueDate) {
    query = query.lte("due_date", filters.dueDate);
  }

  const { data, error } = await query.limit(50);
  if (error) throw error;
  return data;
}

export async function fetchTasksForToday(userId: string) {
  const supabase = createClient();
  const today = new Date().toISOString().split("T")[0];

  const { data, error } = await supabase
    .from("tasks")
    .select("*")
    .eq("user_id", userId)
    .eq("status", "pending")
    .lte("due_date", today)
    .order("due_date", { ascending: true });

  if (error) throw error;
  return data;
}
