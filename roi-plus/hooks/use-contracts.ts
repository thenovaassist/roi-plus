"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  fetchContractTemplates,
  fetchContractDocuments,
  fetchContractDocument,
  fetchContractSignatures,
} from "@/lib/contracts/queries";
import {
  createContractDocument,
  updateContractDocument,
  sendForSignature,
} from "@/lib/contracts/actions";
import { useAuth } from "@/components/providers/auth-provider";
import { useUser } from "@/hooks/use-user";
import { toast } from "sonner";

export function useContractTemplates() {
  return useQuery({
    queryKey: ["contract-templates"],
    queryFn: fetchContractTemplates,
  });
}

export function useContractDocuments(dealId?: string) {
  return useQuery({
    queryKey: ["contract-documents", dealId],
    queryFn: () => fetchContractDocuments(dealId),
  });
}

export function useContractDocument(id: string) {
  return useQuery({
    queryKey: ["contract-document", id],
    queryFn: () => fetchContractDocument(id),
    enabled: !!id,
  });
}

export function useContractSignatures(contractId: string) {
  return useQuery({
    queryKey: ["contract-signatures", contractId],
    queryFn: () => fetchContractSignatures(contractId),
    enabled: !!contractId,
  });
}

export function useCreateContract() {
  const qc = useQueryClient();
  const { user } = useAuth();
  const { data: profile } = useUser();
  return useMutation({
    mutationFn: (input: {
      deal_id?: string;
      template_id: string;
      title: string;
      field_values: Record<string, unknown>;
      attached_addenda?: string[];
    }) => {
      if (!user?.id || !profile?.organization_id)
        throw new Error("Not authenticated");
      return createContractDocument({
        organization_id: profile.organization_id,
        user_id: user.id,
        ...input,
      });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["contract-documents"] });
      toast.success("Contract created");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useUpdateContract() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      id,
      updates,
    }: {
      id: string;
      updates: Record<string, unknown>;
    }) => updateContractDocument(id, updates),
    onSuccess: (data) => {
      qc.invalidateQueries({ queryKey: ["contract-documents"] });
      qc.invalidateQueries({ queryKey: ["contract-document", data.id] });
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useSendForSignature() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      contractId,
      signers,
    }: {
      contractId: string;
      signers: {
        name: string;
        email: string;
        phone?: string;
        role: string;
      }[];
    }) => sendForSignature(contractId, signers),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["contract-documents"] });
      toast.success("Sent for signature");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}
