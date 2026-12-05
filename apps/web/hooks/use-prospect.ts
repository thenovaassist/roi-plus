"use client";

import { useQuery } from "@tanstack/react-query";
import { fetchProspect, fetchProspectOutreach } from "@/lib/prospects/queries";

export function useProspect(id: string) {
  return useQuery({
    queryKey: ["prospect", id],
    queryFn: () => fetchProspect(id),
    enabled: !!id,
  });
}

export function useProspectOutreach(prospectId: string) {
  return useQuery({
    queryKey: ["prospect-outreach", prospectId],
    queryFn: () => fetchProspectOutreach(prospectId),
    enabled: !!prospectId,
  });
}
