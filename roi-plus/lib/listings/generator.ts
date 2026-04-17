import { generateStructuredResponse } from "@/lib/jarvis/client";

const LISTING_CONTENT_PROMPT = `You are a real estate marketing expert generating listing content. You will receive property details and agent branding. Generate ALL 8 content types in one response.

TONE RULES:
- Under $200K: Approachable, value-focused, great starter home language
- $200-400K: Professional, family-oriented, move-in ready language
- $400K-700K: Polished, upgraded, premium features highlighted
- $700K+: Luxury language, exclusive, architectural details, lifestyle focus

BRANDING: Include the agent's name, brokerage, and contact info where appropriate. Social posts include their handles. Email includes their signature.

RESPOND WITH THIS EXACT JSON STRUCTURE:
{
  "mls_description": "200-300 word professional MLS property description",
  "instagram_caption": "Engaging caption with emoji + 10-15 relevant hashtags",
  "facebook_post": "Longer property post with neighborhood context + CTA",
  "tiktok_script": "30-60 sec video script with [SHOT] markers for each scene",
  "email_campaign": "Just Listed email with 3 subject line options + body + CTA",
  "flyer_copy": "Open house flyer text: headline, property highlights, agent info",
  "followup_sequence": "3 emails separated by ---EMAIL 2--- and ---EMAIL 3--- markers: thank you, highlights, urgency",
  "tour_script": "Room-by-room video walkthrough narration with [ROOM: name] markers"
}

Return ONLY valid JSON.`;

interface PropertyInput {
  address: string;
  city?: string;
  state?: string;
  zip?: string;
  price?: number;
  beds?: number;
  baths?: number;
  sqft?: number;
  year_built?: number;
  property_type?: string;
  key_features?: string;
  neighborhood?: string;
  open_house_date?: string;
}

interface AgentBranding {
  brand_name: string;
  brokerage?: string;
  phone?: string;
  email?: string;
  website?: string;
  social_instagram?: string;
  social_facebook?: string;
  social_tiktok?: string;
  tagline?: string;
  license_number?: string;
}

interface GeneratedContent {
  mls_description: string;
  instagram_caption: string;
  facebook_post: string;
  tiktok_script: string;
  email_campaign: string;
  flyer_copy: string;
  followup_sequence: string;
  tour_script: string;
}

export async function generateListingContent(
  property: PropertyInput,
  branding: AgentBranding
): Promise<GeneratedContent> {
  const userMessage = JSON.stringify({
    property,
    agent: branding,
  });

  try {
    const { result } = await generateStructuredResponse<GeneratedContent>(
      LISTING_CONTENT_PROMPT,
      userMessage,
      { model: "claude-haiku-4-5-20251001", maxTokens: 4096 }
    );
    return result;
  } catch (error) {
    console.error("Content generation failed:", error);
    throw new Error("Failed to generate listing content. Please try again.");
  }
}

export async function regenerateContentType(
  contentType: string,
  property: PropertyInput,
  branding: AgentBranding,
  instruction?: string
): Promise<string> {
  const prompt = `Generate ONLY a ${contentType} for this real estate listing. ${instruction ? `Additional instruction: ${instruction}` : ""}

Agent: ${branding.brand_name}, ${branding.brokerage ?? ""}
Return ONLY the content text, no JSON wrapping.`;

  const { result } = await generateStructuredResponse<string>(
    prompt,
    JSON.stringify(property),
    { model: "claude-haiku-4-5-20251001", maxTokens: 1024 }
  );

  return typeof result === "string" ? result : String(result);
}
