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

      const { data, error } = await supabase
        .from("users")
        .select("*, organizations(*)")
        .eq("id", authUser.id)
        .single();

      if (error) throw error;
      return data;
    },
    enabled: !!authUser,
  });
}
