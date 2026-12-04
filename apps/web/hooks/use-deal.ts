"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchDeal, fetchMilestones, fetchStakeholders } from "@/lib/deals/queries";
import {
  createMilestone, updateMilestone, completeMilestone, deleteMilestone,
  createStakeholder, deleteStakeholder,
} from "@/lib/deals/actions";
import { toast } from "sonner";
import type { CreateMilestoneInput, UpdateMilestoneInput, CreateStakeholderInput } from "@/lib/deals/schemas";

export function useDeal(id: string) {
  return useQuery({ queryKey: ["deal", id], queryFn: () => fetchDeal(id), enabled: !!id });
}

export function useMilestones(dealId: string) {
  return useQuery({ queryKey: ["milestones", dealId], queryFn: () => fetchMilestones(dealId), enabled: !!dealId });
}

export function useStakeholders(dealId: string) {
  return useQuery({ queryKey: ["stakeholders", dealId], queryFn: () => fetchStakeholders(dealId), enabled: !!dealId });
}

export function useCreateMilestone(dealId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: CreateMilestoneInput) => createMilestone(dealId, input),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["milestones", dealId] }); toast.success("Milestone added"); },
    onError: (error: Error) => toast.error(error.message),
  });
}

export function useUpdateMilestone(dealId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, input }: { id: string; input: UpdateMilestoneInput }) => updateMilestone(id, input),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["milestones", dealId] }); qc.invalidateQueries({ queryKey: ["deal", dealId] }); },
    onError: (error: Error) => toast.error(error.message),
  });
}

export function useCompleteMilestone(dealId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => completeMilestone(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["milestones", dealId] }); toast.success("Milestone completed"); },
    onError: (error: Error) => toast.error(error.message),
  });
}

export function useDeleteMilestone(dealId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => deleteMilestone(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["milestones", dealId] }); toast.success("Milestone removed"); },
    onError: (error: Error) => toast.error(error.message),
  });
}

export function useCreateStakeholder(dealId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: CreateStakeholderInput) => createStakeholder(dealId, input),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["stakeholders", dealId] }); toast.success("Stakeholder added"); },
    onError: (error: Error) => toast.error(error.message),
  });
}

export function useDeleteStakeholder(dealId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => deleteStakeholder(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["stakeholders", dealId] }); toast.success("Stakeholder removed"); },
    onError: (error: Error) => toast.error(error.message),
  });
}
