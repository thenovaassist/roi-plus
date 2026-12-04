"use client";

import { useQuery } from "@tanstack/react-query";
import { createClient } from "@/lib/supabase/client";
import { useAuth } from "@/components/providers/auth-provider";

export function useUser() {
  const { user: authUser } = useAuth();
  const supabase = createClient();

  return useQuery({
    queryKey: ["user-profile", authUser?.id],
    queryFn: async () => {
      if (!authUser) return null;

      // Fetch user profile
      const { data: user, error: userError } = await supabase
        .from("users")
        .select("*")
        .eq("id", authUser.id)
        .single();

      if (userError) throw userError;

      // Fetch organization separately (avoids PostgREST embedding issues)
      let organization = null;
      if (user.organization_id) {
        const { data: org } = await supabase
          .from("organizations")
          .select("*")
          .eq("id", user.organization_id)
          .single();
        organization = org;
      }

      return { ...user, organization };
    },
    enabled: !!authUser,
  });
}
