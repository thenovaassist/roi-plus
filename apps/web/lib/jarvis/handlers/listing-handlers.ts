import type { ActionHandler } from "@/lib/jarvis/action-types";
import { registerAction } from "@/lib/jarvis/action-executor";

const handleCreateListingContent: ActionHandler = async (data, context) => {
  const address = (data.property_address as string) ?? (data.deal_search as string);
  if (!address) {
    return { success: false, message: "I need a property address to generate listing content." };
  }

  // Create a task directing the agent to the Listing Studio UI
  await context.supabase.from("tasks").insert({
    organization_id: context.organizationId,
    user_id: context.userId,
    title: `Generate listing content for ${address}`,
    description: `Go to Listing Studio to generate all 8 content types for ${address}. Link: /listings/new`,
    status: "pending",
  } as any);

  return {
    success: true,
    message: `I've created a task to generate listing content for ${address}. Head to the Listing Studio to fill in the property details and generate all 8 content types.`,
  };
};

const handleGetListingContent: ActionHandler = async (data, context) => {
  const address = (data.property_address as string) ?? (data.deal_search as string);
  if (!address) {
    return { success: false, message: "Which property's listing content do you want?" };
  }

  const { data: listings } = await context.supabase
    .from("listing_content")
    .select("id, property_address, mls_description, instagram_caption, facebook_post, tiktok_script, email_campaign, flyer_copy, followup_sequence, tour_script")
    .eq("organization_id", context.organizationId)
    .ilike("property_address", `%${address}%`)
    .limit(1);

  if (!listings || listings.length === 0) {
    return { success: false, message: `No listing content found for "${address}". Create it in the Listing Studio.` };
  }

  const listing = listings[0] as any;
  const contentTypes = [
    listing.mls_description && "MLS",
    listing.instagram_caption && "Instagram",
    listing.facebook_post && "Facebook",
    listing.tiktok_script && "TikTok",
    listing.email_campaign && "Email",
    listing.flyer_copy && "Flyer",
    listing.followup_sequence && "Follow-up",
    listing.tour_script && "Tour",
  ].filter(Boolean);

  // Read back the MLS description via voice
  const mls = listing.mls_description
    ? listing.mls_description.substring(0, 300) + (listing.mls_description.length > 300 ? "..." : "")
    : "No MLS description generated yet.";

  return {
    success: true,
    message: `${listing.property_address} has ${contentTypes.length} content types: ${contentTypes.join(", ")}. MLS: ${mls}`,
    data: { listing_id: listing.id },
  };
};

const handleRegenerateContent: ActionHandler = async (data, context) => {
  const address = (data.property_address as string) ?? (data.deal_search as string);
  const contentType = data.content_type as string;
  const instruction = data.instruction as string | undefined;

  if (!address) {
    return { success: false, message: "Which property's content should I regenerate?" };
  }
  if (!contentType) {
    return { success: false, message: "Which content type? MLS, Instagram, Facebook, TikTok, Email, Flyer, Follow-up, or Tour?" };
  }

  // Map short names to DB field names
  const typeMap: Record<string, string> = {
    mls: "mls_description",
    instagram: "instagram_caption",
    facebook: "facebook_post",
    tiktok: "tiktok_script",
    email: "email_campaign",
    flyer: "flyer_copy",
    followup: "followup_sequence",
    tour: "tour_script",
  };

  const dbField = typeMap[contentType.toLowerCase()] ?? contentType;

  const taskTitle = `Regenerate ${contentType} for ${address}`;
  const taskDesc = instruction
    ? `Regenerate the ${contentType} content for ${address} with instruction: "${instruction}". Use the Listing Studio.`
    : `Regenerate the ${contentType} content for ${address}. Use the Listing Studio.`;

  await context.supabase.from("tasks").insert({
    organization_id: context.organizationId,
    user_id: context.userId,
    title: taskTitle,
    description: taskDesc,
    status: "pending",
  } as any);

  return {
    success: true,
    message: `I've created a task to regenerate the ${contentType} content for ${address}.${instruction ? ` Style: ${instruction}.` : ""} Head to the Listing Studio to regenerate.`,
  };
};

export function registerListingHandlers(): void {
  registerAction("CREATE_LISTING_CONTENT", handleCreateListingContent);
  registerAction("GET_LISTING_CONTENT", handleGetListingContent);
  registerAction("REGENERATE_CONTENT", handleRegenerateContent);
}
