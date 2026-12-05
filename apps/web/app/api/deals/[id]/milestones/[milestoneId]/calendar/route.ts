import { NextResponse } from "next/server";
import { createServerSupabaseClient } from "@/lib/supabase/server";
import { generateIcs } from "@/lib/calendar/ics";

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ id: string; milestoneId: string }> }
) {
  const { id: dealId, milestoneId } = await params;
  const supabase = await createServerSupabaseClient();

  // Fetch milestone with deal info
  const { data: milestone, error: milestoneError } = await supabase
    .from("deal_milestones")
    .select("*, deal:deals(property_address, city, state)")
    .eq("id", milestoneId)
    .single();

  if (milestoneError || !milestone) {
    return NextResponse.json({ error: "Milestone not found" }, { status: 404 });
  }

  if (!milestone.milestone_date) {
    return NextResponse.json({ error: "Milestone has no date set" }, { status: 400 });
  }

  const deal = (milestone as unknown as { deal: { property_address: string; city: string | null; state: string | null } | null }).deal;

  const icsContent = generateIcs({
    title: `${milestone.label} — ${deal?.property_address ?? "Deal"}`,
    date: milestone.milestone_date,
    description: milestone.notes ?? `Deal milestone: ${milestone.label}`,
    location: deal ? `${deal.property_address}, ${deal.city ?? ""} ${deal.state ?? ""}`.trim() : undefined,
  });

  return new NextResponse(icsContent, {
    headers: {
      "Content-Type": "text/calendar; charset=utf-8",
      "Content-Disposition": `attachment; filename="${milestone.label.replace(/\s+/g, "-")}.ics"`,
    },
  });
}
