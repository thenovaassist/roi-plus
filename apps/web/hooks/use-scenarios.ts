"use client";

import { useQuery } from "@tanstack/react-query";
import { fetchScenarios, fetchScenario, fetchSessionsForScenario } from "@/lib/training/queries";
import { useAuth } from "@/components/providers/auth-provider";

export function useScenarios(filters?: { type?: string; difficulty?: string; tag?: string }) {
  return useQuery({ queryKey: ["scenarios", filters], queryFn: () => fetchScenarios(filters) });
}

export function useScenario(id: string) {
  return useQuery({ queryKey: ["scenario", id], queryFn: () => fetchScenario(id), enabled: !!id });
}

export function useScenarioHistory(scenarioId: string) {
  const { user } = useAuth();
  return useQuery({
    queryKey: ["scenario-history", scenarioId, user?.id],
    queryFn: () => fetchSessionsForScenario(scenarioId, user!.id),
    enabled: !!user && !!scenarioId,
  });
}
