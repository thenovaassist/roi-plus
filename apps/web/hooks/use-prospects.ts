"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchProspects, fetchOutreachQueue, fetchProspectStats } from "@/lib/prospects/queries";
import { createProspect, updateProspect, archiveProspect, approveOutreach, convertProspectToContact } from "@/lib/prospects/actions";
import { useAuth } from "@/components/providers/auth-provider";
import { useUser } from "@/hooks/use-user";
import { toast } from "sonner";
import type { CreateProspectInput, UpdateProspectInput } from "@/lib/prospects/schemas";

export function useProspects(filters?: { stage?: string; source?: string; minScore?: number; search?: string }) {
  return useQuery({
    queryKey: ["prospects", filters],
    queryFn: () => fetchProspects(filters),
  });
}

export function useOutreachQueue() {
  return useQuery({
    queryKey: ["prospects", "outreach-queue"],
    queryFn: fetchOutreachQueue,
  });
}

export function useProspectStats() {
  return useQuery({
    queryKey: ["prospects", "stats"],
    queryFn: fetchProspectStats,
  });
}

export function useCreateProspect() {
  const qc = useQueryClient();
  const { user } = useAuth();
  const { data: profile } = useUser();
  return useMutation({
    mutationFn: (input: CreateProspectInput) => {
      if (!user?.id || !profile?.organization_id) throw new Error("Not authenticated");
      return createProspect(input, user.id, profile.organization_id);
    },
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["prospects"] }); toast.success("Prospect added"); },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useUpdateProspect() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, input }: { id: string; input: UpdateProspectInput }) => updateProspect(id, input),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["prospects"] }); },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useArchiveProspect() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => archiveProspect(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["prospects"] }); toast.success("Prospect archived"); },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useApproveOutreach() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => approveOutreach(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["prospects"] }); toast.success("Outreach approved"); },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useConvertProspect() {
  const qc = useQueryClient();
  const { data: profile } = useUser();
  return useMutation({
    mutationFn: (prospectId: string) => {
      if (!profile?.organization_id) throw new Error("Not authenticated");
      return convertProspectToContact(prospectId, profile.organization_id);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["prospects"] });
      qc.invalidateQueries({ queryKey: ["contacts"] });
      toast.success("Prospect converted to contact");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}
