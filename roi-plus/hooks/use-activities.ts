"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchActivities } from "@/lib/deals/queries";
import { addActivityNote } from "@/lib/deals/actions";
import { useAuth } from "@/components/providers/auth-provider";
import { useUser } from "@/hooks/use-user";
import { toast } from "sonner";

export function useActivities(entityType: "deal" | "contact", entityId: string) {
  return useQuery({
    queryKey: ["activities", entityType, entityId],
    queryFn: () => fetchActivities(entityType, entityId),
    enabled: !!entityId,
  });
}

export function useAddNote(entityType: "deal" | "contact", entityId: string) {
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const { data: profile } = useUser();

  return useMutation({
    mutationFn: (content: string) => {
      if (!user?.id || !profile?.organization_id) throw new Error("User not authenticated");
      return addActivityNote(profile.organization_id, entityType, entityId, content, user.id);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["activities", entityType, entityId] });
      toast.success("Note added");
    },
    onError: (error: Error) => toast.error(error.message),
  });
}
