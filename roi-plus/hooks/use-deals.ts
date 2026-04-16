"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchDeals } from "@/lib/deals/queries";
import { createDeal, updateDeal, deleteDeal } from "@/lib/deals/actions";
import { useAuth } from "@/components/providers/auth-provider";
import { useUser } from "@/hooks/use-user";
import { toast } from "sonner";
import type { CreateDealInput, UpdateDealInput } from "@/lib/deals/schemas";

type DealStatus = "active" | "pending" | "closed" | "fallen_through" | "archived" | "all";

export function useDeals(status?: DealStatus) {
  return useQuery({
    queryKey: ["deals", status ?? "all"],
    queryFn: () => fetchDeals(status),
  });
}

export function useCreateDeal() {
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const { data: profile } = useUser();

  return useMutation({
    mutationFn: (input: CreateDealInput) => {
      if (!user?.id || !profile?.organization_id) throw new Error("User not authenticated");
      return createDeal(input, user.id, profile.organization_id);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["deals"] });
      toast.success("Deal created");
    },
    onError: (error: Error) => toast.error(error.message),
  });
}

export function useUpdateDeal() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, input }: { id: string; input: UpdateDealInput }) => updateDeal(id, input),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["deals"] });
      queryClient.invalidateQueries({ queryKey: ["deal", data.id] });
      toast.success("Deal updated");
    },
    onError: (error: Error) => toast.error(error.message),
  });
}

export function useDeleteDeal() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => deleteDeal(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["deals"] });
      toast.success("Deal deleted");
    },
    onError: (error: Error) => toast.error(error.message),
  });
}
