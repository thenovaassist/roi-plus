"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchSessions, fetchTrainingStats } from "@/lib/training/queries";
import { createSession, saveSessionResults } from "@/lib/training/actions";
import { useAuth } from "@/components/providers/auth-provider";
import { useUser } from "@/hooks/use-user";
import { toast } from "sonner";

export function useTrainingSessions() {
  const { user } = useAuth();
  return useQuery({
    queryKey: ["training-sessions", user?.id],
    queryFn: () => fetchSessions(user!.id),
    enabled: !!user,
  });
}

export function useTrainingStats() {
  const { user } = useAuth();
  return useQuery({
    queryKey: ["training-stats", user?.id],
    queryFn: () => fetchTrainingStats(user!.id),
    enabled: !!user,
  });
}

export function useCreateSession() {
  const qc = useQueryClient();
  const { user } = useAuth();
  const { data: profile } = useUser();

  return useMutation({
    mutationFn: (input: { scenario_id: string; scenario_title: string; scenario_type: string; difficulty: string; deal_id?: string }) => {
      if (!user?.id || !profile?.organization_id) throw new Error("Not authenticated");
      return createSession({ organization_id: profile.organization_id, user_id: user.id, ...input });
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["training-sessions"] }),
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useSaveResults() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ sessionId, results }: { sessionId: string; results: Parameters<typeof saveSessionResults>[1] }) =>
      saveSessionResults(sessionId, results),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["training-sessions"] });
      qc.invalidateQueries({ queryKey: ["training-stats"] });
    },
    onError: (e: Error) => toast.error(e.message),
  });
}
