"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchContacts, fetchContact } from "@/lib/contacts/queries";
import { createContact, updateContact } from "@/lib/contacts/actions";
import { useAuth } from "@/components/providers/auth-provider";
import { useUser } from "@/hooks/use-user";
import { toast } from "sonner";

export function useContacts(filters?: { stage?: string; source?: string; search?: string }) {
  return useQuery({
    queryKey: ["contacts", filters],
    queryFn: () => fetchContacts(filters),
  });
}

export function useContact(id: string) {
  return useQuery({
    queryKey: ["contact", id],
    queryFn: () => fetchContact(id),
    enabled: !!id,
  });
}

export function useCreateContact() {
  const queryClient = useQueryClient();
  const { data: profile } = useUser();

  return useMutation({
    mutationFn: (input: Parameters<typeof createContact>[0]) => {
      if (!profile?.organization_id) throw new Error("Not authenticated");
      return createContact({ ...input, organization_id: profile.organization_id });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["contacts"] });
      toast.success("Contact created");
    },
    onError: (error: Error) => toast.error(error.message),
  });
}

export function useUpdateContact() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ id, input }: { id: string; input: Parameters<typeof updateContact>[1] }) =>
      updateContact(id, input),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["contacts"] });
      queryClient.invalidateQueries({ queryKey: ["contact", data.id] });
      toast.success("Contact updated");
    },
    onError: (error: Error) => toast.error(error.message),
  });
}
