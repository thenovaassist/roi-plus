import { createServiceRoleClient } from "@/lib/supabase/server";
import type { DealContext } from "@/lib/jarvis/types";

export async function buildDealContexts(organizationId: string): Promise<DealContext[]> {
  const supabase = createServiceRoleClient();
  const now = new Date();

  // Fetch all active deals for this organization
  const { data: deals, error: dealsError } = await supabase
    .from("deals")
    .select("*")
    .eq("organization_id", organizationId)
    .in("status", ["active", "pending"])
    .order("health_score", { ascending: true });

  if (dealsError || !deals) return [];

  const contexts: DealContext[] = [];

  for (const deal of deals) {
    // Fetch client name
    let clientName = "Unknown Client";
    if (deal.client_contact_id) {
      const { data: contact } = await supabase
        .from("contacts")
        .select("first_name, last_name")
        .eq("id", deal.client_contact_id)
        .single();
      if (contact) {
        clientName = `${contact.first_name} ${contact.last_name ?? ""}`.trim();
      }
    }

    // Fetch milestones
    const { data: milestones } = await supabase
      .from("deal_milestones")
      .select("label, status, milestone_date")
      .eq("deal_id", deal.id)
      .order("sort_order", { ascending: true });

    // Fetch stakeholders
    const { data: stakeholders } = await supabase
      .from("deal_stakeholders")
      .select("role, name, last_activity_at")
      .eq("deal_id", deal.id);

    // Fetch recent activities (last 10)
    const { data: activities } = await supabase
      .from("activities")
      .select("activity_type, content, created_at")
      .eq("entity_type", "deal")
      .eq("entity_id", deal.id)
      .order("created_at", { ascending: false })
      .limit(10);

    // Calculate days to close
    let daysToClose: number | null = null;
    if (deal.projected_close_date) {
      const closeDate = new Date(deal.projected_close_date);
      daysToClose = Math.ceil((closeDate.getTime() - now.getTime()) / (1000 * 60 * 60 * 24));
    }

    contexts.push({
      id: deal.id,
      property_address: deal.property_address,
      client_name: clientName,
      type: deal.type,
      status: deal.status,
      health_score: deal.health_score ?? 100,
      contract_price: deal.contract_price,
      projected_close_date: deal.projected_close_date,
      days_to_close: daysToClose,
      milestones: (milestones ?? []).map((m) => ({
        label: m.label,
        status: m.status,
        milestone_date: m.milestone_date,
        days_until: m.milestone_date
          ? Math.ceil((new Date(m.milestone_date).getTime() - now.getTime()) / (1000 * 60 * 60 * 24))
          : null,
      })),
      stakeholders: (stakeholders ?? []).map((s) => ({
        role: s.role,
        name: s.name,
        last_activity_days_ago: s.last_activity_at
          ? Math.floor((now.getTime() - new Date(s.last_activity_at).getTime()) / (1000 * 60 * 60 * 24))
          : null,
      })),
      recent_activities: (activities ?? []).map((a) => ({
        type: a.activity_type,
        content: a.content,
        created_at: a.created_at,
      })),
    });
  }

  return contexts;
}
