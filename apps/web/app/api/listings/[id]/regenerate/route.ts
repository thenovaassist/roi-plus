import { NextResponse } from "next/server";
import { createServerSupabaseClient } from "@/lib/supabase/server";
import { regenerateContentType } from "@/lib/listings/generator";

const VALID_CONTENT_TYPES = [
  "mls_description",
  "instagram_caption",
  "facebook_post",
  "tiktok_script",
  "email_campaign",
  "flyer_copy",
  "followup_sequence",
  "tour_script",
] as const;

export async function POST(
  request: Request,
  { params }: { params: Promise<{ id: string }> }
) {
  const { id } = await params;

  const supabase = await createServerSupabaseClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const { content_type, instruction } = await request.json();

  if (!content_type || !VALID_CONTENT_TYPES.includes(content_type)) {
    return NextResponse.json(
      { error: `Invalid content_type. Must be one of: ${VALID_CONTENT_TYPES.join(", ")}` },
      { status: 400 }
    );
  }

  // Get the listing content
  const { data: listing, error: fetchError } = await supabase
    .from("listing_content")
    .select("*")
    .eq("id", id)
    .single();

  if (fetchError || !listing) {
    return NextResponse.json({ error: "Listing content not found" }, { status: 404 });
  }

  // Get user branding from preferences
  const { data: profile } = await supabase
    .from("users")
    .select("full_name, phone, email, preferences")
    .eq("id", user.id)
    .single();

  const prefs = ((profile?.preferences as Record<string, any>) ?? {});
  const branding = {
    brand_name: prefs.branding?.brand_name ?? profile?.full_name ?? "Agent",
    brokerage: prefs.branding?.brokerage ?? "",
    phone: profile?.phone ?? "",
    email: profile?.email ?? "",
    website: prefs.branding?.website ?? "",
    social_instagram: prefs.branding?.social_instagram ?? "",
    social_facebook: prefs.branding?.social_facebook ?? "",
    social_tiktok: prefs.branding?.social_tiktok ?? "",
    tagline: prefs.branding?.tagline ?? "",
    license_number: prefs.branding?.license_number ?? "",
  };

  const propertyData = (listing.property_data as Record<string, any>) ?? {};
  const property = {
    address: listing.property_address,
    city: propertyData.city,
    state: propertyData.state,
    zip: propertyData.zip,
    price: propertyData.price,
    beds: propertyData.beds,
    baths: propertyData.baths,
    sqft: propertyData.sqft,
    year_built: propertyData.year_built,
    property_type: propertyData.property_type,
    key_features: propertyData.key_features,
    neighborhood: propertyData.neighborhood,
    open_house_date: propertyData.open_house_date,
  };

  try {
    const newContent = await regenerateContentType(
      content_type,
      property,
      branding,
      instruction
    );

    // Update just that field
    const { error: updateError } = await supabase
      .from("listing_content")
      .update({ [content_type]: newContent, updated_at: new Date().toISOString() } as any)
      .eq("id", id);

    if (updateError) throw updateError;

    return NextResponse.json({ content: newContent });
  } catch (error) {
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "Regeneration failed" },
      { status: 500 }
    );
  }
}
