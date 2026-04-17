"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchListingContents, fetchListingContent } from "@/lib/listings/queries";
import { createListingContent, updateListingContent } from "@/lib/listings/actions";
import { useAuth } from "@/components/providers/auth-provider";
import { useUser } from "@/hooks/use-user";
import { toast } from "sonner";

export function useListingContents() {
  return useQuery({
    queryKey: ["listing-contents"],
    queryFn: fetchListingContents,
  });
}

export function useListingContent(id: string) {
  return useQuery({
    queryKey: ["listing-content", id],
    queryFn: () => fetchListingContent(id),
    enabled: !!id,
  });
}

export function useCreateListingContent() {
  const qc = useQueryClient();
  const { user } = useAuth();
  const { data: profile } = useUser();

  return useMutation({
    mutationFn: (input: {
      deal_id?: string;
      property_address: string;
      property_data: Record<string, unknown>;
      mls_description?: string;
      instagram_caption?: string;
      facebook_post?: string;
      tiktok_script?: string;
      email_campaign?: string;
      flyer_copy?: string;
      followup_sequence?: string;
      tour_script?: string;
    }) => {
      if (!user?.id || !profile?.organization_id) throw new Error("Not authenticated");
      return createListingContent({ organization_id: profile.organization_id, user_id: user.id, ...input });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["listing-contents"] });
      toast.success("Listing content created");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useUpdateListingContent() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, updates }: { id: string; updates: Record<string, unknown> }) =>
      updateListingContent(id, updates),
    onSuccess: (data) => {
      qc.invalidateQueries({ queryKey: ["listing-contents"] });
      qc.invalidateQueries({ queryKey: ["listing-content", data.id] });
      toast.success("Content saved");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}
