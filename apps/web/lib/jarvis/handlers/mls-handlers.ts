import type { ActionHandler, ActionContext } from "@/lib/jarvis/action-types";
import { registerAction } from "@/lib/jarvis/action-executor";

/**
 * Jarvis's MLS search. Reads the team's copy of its licensed MLS feed (workforce.mls_listings), which
 * Scout's sync keeps fresh. Jarvis never calls the MLS itself and never uses an agent's MLS login:
 * the app and the workforce talk only through the database, and row-level security limits every read
 * to the signed-in agent's team.
 */

type Row = {
  listing_key: string;
  listing_id: string | null;
  status: string | null;
  price: number | null;
  close_price: number | null;
  close_date: string | null;
  beds: number | null;
  baths: number | null;
  sqft: number | null;
  city: string | null;
  zip: string | null;
  address: string | null;
};

const MAX_RESULTS = 10; // matches integrations.mls.search_limit in config/policy.defaults.yaml
const STATUSES: Record<string, string> = { active: "Active", pending: "Pending", closed: "Closed" };

const num = (v: unknown): number | undefined => {
  const n = typeof v === "string" ? Number(v.replace(/[$,\s]/g, "").replace(/k$/i, "000")) : Number(v);
  return Number.isFinite(n) && n > 0 ? n : undefined;
};
const money = (n: number | null) => (n == null ? "price n/a" : `$${Math.round(Number(n)).toLocaleString()}`);

async function teamSlug(context: ActionContext): Promise<string | null> {
  // organizations.slug comes from the workforce migration (00010) and isn't in the generated types yet
  const { data } = await (context.supabase as unknown as { from: (t: string) => any })
    .from("organizations")
    .select("slug")
    .eq("id", context.organizationId)
    .single();
  return (data as { slug?: string } | null)?.slug ?? null;
}

function listingsTable(context: ActionContext) {
  // The workforce schema is outside the app's generated types; RLS (org_read) still applies.
  return (context.supabase as unknown as { schema: (s: string) => { from: (t: string) => any } })
    .schema("workforce")
    .from("mls_listings");
}

function describe(r: Row, closed: boolean): string {
  const where = r.address ?? `${r.city ?? ""} ${r.zip ?? ""}`.trim();
  const size = [r.beds != null ? `${Number(r.beds)} bd` : null, r.baths != null ? `${Number(r.baths)} ba` : null,
    r.sqft != null ? `${Math.round(Number(r.sqft)).toLocaleString()} sqft` : null].filter(Boolean).join(", ");
  const price = closed ? `sold ${money(r.close_price ?? r.price)}${r.close_date ? ` on ${r.close_date}` : ""}` : money(r.price);
  return `${where}: ${price}${size ? `, ${size}` : ""}`;
}

const handleSearchMls: ActionHandler = async (data, context) => {
  const slug = await teamSlug(context);
  if (!slug) return { success: false, message: "I couldn't find your team's workspace." };

  const status = STATUSES[String(data.status ?? "active").toLowerCase()] ?? "Active";
  const limit = Math.min(num(data.limit) ?? 5, MAX_RESULTS);
  let q = listingsTable(context).select("*").eq("organization_id", slug).eq("status", status);

  const minPrice = num(data.min_price);
  const maxPrice = num(data.max_price);
  const minBeds = num(data.min_beds);
  const minBaths = num(data.min_baths);
  if (minPrice) q = q.gte("price", minPrice);
  if (maxPrice) q = q.lte("price", maxPrice);
  if (minBeds) q = q.gte("beds", minBeds);
  if (minBaths) q = q.gte("baths", minBaths);
  if (data.zip) q = q.eq("zip", String(data.zip).trim());
  if (data.city) q = q.ilike("city", String(data.city).trim());
  if (data.property_type) q = q.ilike("property_type", String(data.property_type).trim());

  const order = status === "Closed" ? "close_date" : "modified_at";
  const { data: rows, error } = await q.order(order, { ascending: false }).limit(limit);
  if (error) {
    return { success: false, message: "MLS search isn't available yet. Your team's licensed MLS feed has to be set up first." };
  }
  const list = (rows ?? []) as Row[];
  if (list.length === 0) {
    const { count } = await listingsTable(context).select("listing_key", { count: "exact", head: true }).eq("organization_id", slug);
    return {
      success: true,
      message: count
        ? `No ${status.toLowerCase()} listings match that. Want me to widen the price or area?`
        : "MLS search isn't on yet. Once your brokerage's licensed MLS feed is approved and added in setup, I can search it.",
    };
  }
  const closed = status === "Closed";
  return {
    success: true,
    message: `Found ${list.length} ${status.toLowerCase()} listing${list.length === 1 ? "" : "s"}: ` +
      list.map((r) => describe(r, closed)).join("; ") + ".",
    data: { listings: list },
  };
};

const handleGetComps: ActionHandler = async (data, context) => {
  if (!data.zip) return { success: false, message: "Which ZIP code should I pull sold comps for?" };
  return handleSearchMls({ ...data, status: "closed", limit: data.limit ?? 5 }, context);
};

export function registerMlsHandlers(): void {
  registerAction("SEARCH_MLS", handleSearchMls);
  registerAction("GET_COMPS", handleGetComps);
}
