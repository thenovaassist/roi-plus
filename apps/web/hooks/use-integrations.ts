"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchIntegrations } from "@/lib/integrations/queries";
import { connectIntegration, disconnectIntegration } from "@/lib/integrations/actions";
import { useAuth } from "@/components/providers/auth-provider";
import { useUser } from "@/hooks/use-user";
import { toast } from "sonner";

export function useIntegrations() {
  return useQuery({
    queryKey: ["integrations"],
    queryFn: fetchIntegrations,
  });
}

export function useConnectIntegration() {
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const { data: profile } = useUser();

  return useMutation({
    mutationFn: (input: {
      provider: string;
      type: "email" | "crm" | "calendar" | "sms" | "data";
      credentials: Record<string, string>;
      config?: Record<string, unknown>;
    }) => {
      if (!user?.id || !profile?.organization_id) throw new Error("Not authenticated");
      return connectIntegration({
        organization_id: profile.organization_id,
        user_id: user.id,
        ...input,
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["integrations"] });
      toast.success("Integration connected");
    },
    onError: (error: Error) => toast.error(error.message),
  });
}

export function useDisconnectIntegration() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => disconnectIntegration(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["integrations"] });
      toast.success("Integration disconnected");
    },
    onError: (error: Error) => toast.error(error.message),
  });
}
