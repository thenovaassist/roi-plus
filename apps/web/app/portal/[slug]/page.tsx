import { createServiceRoleClient } from "@/lib/supabase/server";
import { ClientPortalView } from "@/components/modules/deals/client-portal-view";
import { notFound } from "next/navigation";

export default async function PortalPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const supabase = createServiceRoleClient();

  const { data: deal, error } = await supabase
    .from("deals")
    .select(`
      property_address, city, state, zip, type, status,
      projected_close_date,
      agent:users(full_name, email, phone),
      milestones:deal_milestones(label, milestone_date, status, sort_order)
    `)
    .eq("client_portal_slug", slug)
    .single();

  if (error || !deal) {
    notFound();
  }

  return (
    <div className="min-h-screen bg-background">
      <ClientPortalView deal={deal as any} />
    </div>
  );
}
