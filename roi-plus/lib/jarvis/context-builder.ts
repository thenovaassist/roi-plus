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

  // Filter deals to reduce token usage: only process deals that need attention
  const fourteenDaysFromNow = new Date(now.getTime() + 14 * 24 * 60 * 60 * 1000);
  const sevenDaysAgo = new Date(now.getTime() - 7 * 24 * 60 * 60 * 1000);

  // Pre-fetch milestones for all deals to enable milestone-based filtering
  const allDealIds = deals.map((d) => d.id);
  const { data: allMilestones } = await supabase
    .from("deal_milestones")
    .select("deal_id, status, milestone_date")
    .in("deal_id", allDealIds.length > 0 ? allDealIds : ["none"]);

  const milestoneLookup = new Map<string, typeof allMilestones>();
  for (const m of allMilestones ?? []) {
    const existing = milestoneLookup.get(m.deal_id) ?? [];
    existing.push(m);
    milestoneLookup.set(m.deal_id, existing);
  }

  let filteredDeals = deals.filter((deal) => {
    // Low health score
    if ((deal.health_score ?? 100) < 80) return true;
    // Updated in last 7 days
    if (deal.updated_at && new Date(deal.updated_at) > sevenDaysAgo) return true;
    // Check milestones: due within 14 days or overdue
    const dealMilestones = milestoneLookup.get(deal.id) ?? [];
    for (const m of dealMilestones) {
      if (!m.milestone_date) continue;
      const mDate = new Date(m.milestone_date);
      // Overdue milestone (not complete and date is past)
      if (m.status !== "complete" && mDate < now) return true;
      // Milestone due within 14 days
      if (m.status !== "complete" && mDate >= now && mDate <= fourteenDaysFromNow) return true;
    }
    return false;
  });

  // If nothing matched, fall back to 10 most recently updated deals
  if (filteredDeals.length === 0) {
    filteredDeals = [...deals]
      .sort((a, b) => new Date(b.updated_at ?? 0).getTime() - new Date(a.updated_at ?? 0).getTime())
      .slice(0, 10);
  }

  // Batch fetch all client contacts (fixes N+1 query)
  const clientIds = filteredDeals
    .map((d) => d.client_contact_id)
    .filter((id): id is string => id !== null && id !== undefined);

  const { data: contacts } = await supabase
    .from("contacts")
    .select("id, first_name, last_name")
    .in("id", clientIds.length > 0 ? clientIds : ["none"]);

  const contactMap = new Map(
    (contacts ?? []).map((c) => [c.id, `${c.first_name} ${c.last_name ?? ""}`.trim()])
  );

  const contexts: DealContext[] = [];

  for (const deal of filteredDeals) {
    const clientName = (deal.client_contact_id ? contactMap.get(deal.client_contact_id) : undefined) ?? "Unknown Client";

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
