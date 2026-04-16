import type { ActionHandler } from "@/lib/jarvis/action-types";
import { registerAction } from "@/lib/jarvis/action-executor";

const handleCreateTask: ActionHandler = async (data, context) => {
  const title = data.title as string;
  if (!title) return { success: false, message: "What's the task?" };

  const { data: task, error } = await context.supabase
    .from("tasks")
    .insert({
      organization_id: context.organizationId,
      user_id: context.userId,
      title,
      description: (data.description as string) ?? null,
      source: "jarvis",
      due_date: (data.due_date as string) ?? null,
      related_entity_type: (data.related_entity_type as string) ?? null,
      related_entity_id: (data.related_entity_id as string) ?? null,
      status: "pending",
    })
    .select()
    .single();

  if (error) return { success: false, message: `Failed to create task: ${error.message}` };

  const dueMsg = data.due_date ? ` for ${data.due_date}` : "";
  return { success: true, message: `Task added${dueMsg}: ${title}`, data: { task_id: task.id } };
};

const handleCompleteTask: ActionHandler = async (data, context) => {
  const search = (data.task_search as string) ?? (data.title as string) ?? "";
  if (!search) return { success: false, message: "Which task should I complete?" };

  const { data: tasks } = await context.supabase
    .from("tasks")
    .select("id, title")
    .eq("user_id", context.userId)
    .eq("status", "pending")
    .ilike("title", `%${search}%`)
    .limit(5);

  if (!tasks || tasks.length === 0) return { success: false, message: `No pending task matching "${search}".` };
  if (tasks.length > 1) return { success: false, message: `Multiple tasks match: ${tasks.map((t) => t.title).join(", ")}. Which one?` };

  await context.supabase.from("tasks").update({ status: "completed", completed_at: new Date().toISOString() }).eq("id", tasks[0].id);
  return { success: true, message: `Done — "${tasks[0].title}" completed.` };
};

const handleGetTasks: ActionHandler = async (data, context) => {
  const statusFilter = (data.status as string) ?? "pending";
  const today = new Date().toISOString().split("T")[0];

  let query = context.supabase
    .from("tasks")
    .select("id, title, due_date, status")
    .eq("user_id", context.userId)
    .order("due_date", { ascending: true, nullsFirst: false })
    .limit(10);

  if (statusFilter === "overdue") {
    query = query.eq("status", "pending").lt("due_date", today);
  } else if (statusFilter === "today") {
    query = query.eq("status", "pending").lte("due_date", today);
  } else {
    query = query.eq("status", statusFilter as any);
  }

  const { data: tasks } = await query;
  if (!tasks || tasks.length === 0) return { success: true, message: "No tasks found. You're all caught up!" };

  const summary = tasks.map((t) => `${t.title}${t.due_date ? ` (due ${t.due_date})` : ""}`).join(". ");
  return { success: true, message: `${tasks.length} tasks: ${summary}` };
};

const handleDismissTask: ActionHandler = async (data, context) => {
  const search = (data.task_search as string) ?? (data.title as string) ?? "";
  if (!search) return { success: false, message: "Which task?" };

  const { data: tasks } = await context.supabase
    .from("tasks")
    .select("id, title")
    .eq("user_id", context.userId)
    .eq("status", "pending")
    .ilike("title", `%${search}%`)
    .limit(3);

  if (!tasks || tasks.length === 0) return { success: false, message: `No pending task matching "${search}".` };
  if (tasks.length > 1) return { success: false, message: `Multiple matches: ${tasks.map((t) => t.title).join(", ")}. Which one?` };

  await context.supabase.from("tasks").update({ status: "dismissed" } as any).eq("id", tasks[0].id);
  return { success: true, message: `Removed "${tasks[0].title}".` };
};

export function registerTaskHandlers(): void {
  registerAction("CREATE_TASK", handleCreateTask);
  registerAction("COMPLETE_TASK", handleCompleteTask);
  registerAction("GET_TASKS", handleGetTasks);
  registerAction("DISMISS_TASK", handleDismissTask);
}
