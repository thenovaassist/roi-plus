import { NextResponse } from "next/server";
import { createServerSupabaseClient } from "@/lib/supabase/server";
import { generateListingContent } from "@/lib/listings/generator";

export async function POST(request: Request) {
  const supabase = await createServerSupabaseClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const { data: profile } = await supabase.from("users").select("organization_id, full_name, phone, email, preferences").eq("id", user.id).single();
  if (!profile?.organization_id) return NextResponse.json({ error: "No organization" }, { status: 400 });

  const { property, deal_id } = await request.json();
  if (!property?.address) return NextResponse.json({ error: "Property address required" }, { status: 400 });

  // Extract branding from preferences
  const prefs = (profile.preferences as Record<string, any>) ?? {};
  const branding = {
    brand_name: prefs.branding?.brand_name ?? profile.full_name ?? "Agent",
    brokerage: prefs.branding?.brokerage ?? "",
    phone: profile.phone ?? "",
    email: profile.email ?? "",
    website: prefs.branding?.website ?? "",
    social_instagram: prefs.branding?.social_instagram ?? "",
    social_facebook: prefs.branding?.social_facebook ?? "",
    social_tiktok: prefs.branding?.social_tiktok ?? "",
    tagline: prefs.branding?.tagline ?? "",
    license_number: prefs.branding?.license_number ?? "",
  };

  try {
    const content = await generateListingContent(property, branding);

    // Save to database
    const { data: saved, error } = await supabase.from("listing_content").insert({
      organization_id: profile.organization_id,
      user_id: user.id,
      deal_id: deal_id ?? null,
      property_address: property.address,
      property_data: property as any,
      ...content,
    } as any).select().single();

    if (error) throw error;

    return NextResponse.json({ id: saved.id, ...content });
  } catch (error) {
    return NextResponse.json({ error: error instanceof Error ? error.message : "Generation failed" }, { status: 500 });
  }
}
