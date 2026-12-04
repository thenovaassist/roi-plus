"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { createClient } from "@/lib/supabase/client";
import { useAuth } from "@/components/providers/auth-provider";
import { toast } from "sonner";

export function useInsights() {
  const { user } = useAuth();
  const supabase = createClient();

  return useQuery({
    queryKey: ["jarvis-insights", user?.id],
    queryFn: async () => {
      if (!user) return [];

      const { data, error } = await supabase
        .from("jarvis_insights")
        .select("*")
        .eq("user_id", user.id)
        .eq("status", "active")
        .order("urgency", { ascending: true })
        .order("created_at", { ascending: false });

      if (error) throw error;
      return data ?? [];
    },
    enabled: !!user,
    refetchInterval: 5 * 60 * 1000, // Refresh every 5 minutes
  });
}

export function useGenerateInsights() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async () => {
      const response = await fetch("/api/jarvis/generate", { method: "POST" });
      if (!response.ok) {
        const body = await response.json();
        throw new Error(body.error ?? "Failed to generate insights");
      }
      return response.json();
    },
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["jarvis-insights"] });
      if (data.insights_generated > 0) {
        toast.success(`Jarvis found ${data.insights_generated} insights`);
      } else {
        toast.info("All deals look good — no new insights");
      }
    },
    onError: (error: Error) => toast.error(error.message),
  });
}

export function useDismissInsight() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (insightId: string) => {
      const response = await fetch("/api/jarvis/dismiss", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ insight_id: insightId }),
      });
      if (!response.ok) throw new Error("Failed to dismiss insight");
      return response.json();
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["jarvis-insights"] });
    },
  });
}
