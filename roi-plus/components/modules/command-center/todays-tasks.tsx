"use client";

import { useTodaysTasks, useCompleteTask, useDismissTask } from "@/hooks/use-tasks";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { Check, X, Plus } from "lucide-react";
import { useState } from "react";
import { createClient } from "@/lib/supabase/client";
import { useAuth } from "@/components/providers/auth-provider";
import { useUser } from "@/hooks/use-user";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

export function TodaysTasks() {
  const { data: tasks, isLoading } = useTodaysTasks();
  const completeMutation = useCompleteTask();
  const dismissMutation = useDismissTask();
  const { user } = useAuth();
  const { data: profile } = useUser();
  const queryClient = useQueryClient();
  const [newTask, setNewTask] = useState("");
  const [adding, setAdding] = useState(false);

  async function handleAddTask(e: React.FormEvent) {
    e.preventDefault();
    if (!newTask.trim() || !user?.id || !profile?.organization_id) return;
    setAdding(true);
    const supabase = createClient();
    const { error } = await supabase.from("tasks").insert({
      organization_id: profile.organization_id,
      user_id: user.id,
      title: newTask.trim(),
      source: "manual",
      due_date: new Date().toISOString().split("T")[0],
      status: "pending",
    } as any);
    if (error) {
      toast.error("Failed to add task");
    } else {
      queryClient.invalidateQueries({ queryKey: ["tasks"] });
      setNewTask("");
    }
    setAdding(false);
  }

  if (isLoading) {
    return (
      <div className="space-y-2">
        {Array.from({ length: 4 }).map((_, i) => (
          <Skeleton key={i} className="h-10 w-full rounded-lg" />
        ))}
      </div>
    );
  }

  return (
    <div className="space-y-2">
      {/* Add task input */}
      <form onSubmit={handleAddTask} className="flex gap-2">
        <input
          type="text"
          placeholder="Add a task..."
          value={newTask}
          onChange={(e) => setNewTask(e.target.value)}
          className="flex-1 rounded-lg border bg-background px-3 py-1.5 text-sm outline-none focus:ring-1 focus:ring-ring placeholder:text-muted-foreground/50"
        />
        <Button type="submit" size="sm" variant="outline" disabled={adding || !newTask.trim()}>
          <Plus className="h-3.5 w-3.5" />
        </Button>
      </form>

      {/* Task list */}
      {(!tasks || tasks.length === 0) ? (
        <div className="rounded-lg border border-dashed p-6 text-center">
          <p className="text-sm text-muted-foreground">No tasks for today. You&apos;re all caught up!</p>
        </div>
      ) : (
        tasks.map((task: any) => (
          <div key={task.id} className="group flex items-center gap-3 rounded-lg border px-3 py-2">
            <button
              onClick={() => completeMutation.mutate(task.id)}
              className="flex h-5 w-5 shrink-0 items-center justify-center rounded border-2 border-primary transition-colors hover:bg-primary hover:text-primary-foreground"
            >
              {completeMutation.isPending ? null : <Check className="h-3 w-3 opacity-0 group-hover:opacity-100" />}
            </button>
            <div className="flex-1 min-w-0">
              <p className="text-sm truncate">{task.title}</p>
              {task.due_date && (
                <p className="text-[10px] text-muted-foreground">
                  {new Date(task.due_date) < new Date() ? "Overdue" : `Due ${task.due_date}`}
                  {task.source === "jarvis" && " \u00B7 From Jarvis"}
                </p>
              )}
            </div>
            <button
              onClick={() => dismissMutation.mutate(task.id)}
              className="h-5 w-5 shrink-0 opacity-0 transition-opacity group-hover:opacity-100"
            >
              <X className="h-3.5 w-3.5 text-muted-foreground hover:text-destructive" />
            </button>
          </div>
        ))
      )}
    </div>
  );
}
