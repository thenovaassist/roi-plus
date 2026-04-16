"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchTasks, fetchTasksForToday } from "@/lib/tasks/queries";
import { createTask, completeTask, dismissTask } from "@/lib/tasks/actions";
import { useAuth } from "@/components/providers/auth-provider";
import { useUser } from "@/hooks/use-user";
import { toast } from "sonner";

export function useTasks(filters?: { status?: string; dueDate?: string }) {
  return useQuery({
    queryKey: ["tasks", filters],
    queryFn: () => fetchTasks(filters),
  });
}

export function useTodaysTasks() {
  const { user } = useAuth();
  return useQuery({
    queryKey: ["tasks", "today", user?.id],
    queryFn: () => fetchTasksForToday(user!.id),
    enabled: !!user,
  });
}

export function useCreateTask() {
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const { data: profile } = useUser();

  return useMutation({
    mutationFn: (input: { title: string; description?: string; due_date?: string; related_entity_type?: string; related_entity_id?: string }) => {
      if (!user?.id || !profile?.organization_id) throw new Error("Not authenticated");
      return createTask({
        organization_id: profile.organization_id,
        user_id: user.id,
        source: "jarvis",
        ...input,
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["tasks"] });
      toast.success("Task created");
    },
    onError: (error: Error) => toast.error(error.message),
  });
}

export function useCompleteTask() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => completeTask(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["tasks"] });
      toast.success("Task completed");
    },
    onError: (error: Error) => toast.error(error.message),
  });
}

export function useDismissTask() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => dismissTask(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["tasks"] });
    },
    onError: (error: Error) => toast.error(error.message),
  });
}
