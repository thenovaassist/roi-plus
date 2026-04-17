# Listing Studio — Design Spec

**Date:** 2026-04-15
**Status:** Approved
**Author:** Brainstorming session — Claude + Chato

---

## 1. Overview

The Listing Studio generates professional marketing content for every listing from a single property data input. Agent enters property details once (or pulls from an existing deal) → Claude generates 8 content types: MLS description, Instagram caption, Facebook post, TikTok script, email campaign, open house flyer copy, follow-up email sequence, and virtual tour script. All content is branded with the agent's name, brokerage, logo, colors, and contact info.

---

## 2. Agent Branding System

### Settings → Profile → Branding Section

Expand the existing Profile settings page to include branding fields. Stored in `users.preferences` JSONB column (no new table needed).

**Branding fields:**

| Field | Description | Example |
|---|---|---|
| Brand Name | Personal brand or team name | "The Aranda Group" |
| Brokerage | Required on all marketing | "eXp Realty" |
| Brokerage Logo | Upload image | URL stored |
| Personal Logo | Agent's own logo (optional) | URL stored |
| Brand Color Primary | Hex color picker | #FF6B00 |
| Brand Color Secondary | Hex color picker | #1a1a1a |
| Headshot | Agent photo | Upload image |
| Website | Agent website | www.isaiahrealty.com |
| Social — Instagram | Handle | @isaiahrealty |
| Social — Facebook | Handle or page URL | isaiahrealty |
| Social — TikTok | Handle | @isaiahrealty |
| License Number | Required in most states | 12345678 |
| Tagline | Personal brand tagline | "Your El Paso Real Estate Expert" |

**Stored as:**
```typescript
// users.preferences.branding
{
  brand_name: string,
  brokerage: string,
  brokerage_logo_url: string | null,
  personal_logo_url: string | null,
  brand_color_primary: string,
  brand_color_secondary: string,
  headshot_url: string | null,
  website: string | null,
  social_instagram: string | null,
  social_facebook: string | null,
  social_tiktok: string | null,
  license_number: string | null,
  tagline: string | null,
}
```

Every content generation prompt includes the agent's branding context so Claude can embed their name, brokerage, contact info, and tagline in all generated content.

---

## 3. Content Generation Engine

### Input

**Property data (entered manually or pulled from a deal):**
- Property address, city, state, zip
- Price
- Beds, baths, sqft, year built, lot size
- Property type (SFR, condo, townhouse, multi)
- Key features (textarea — agent highlights selling points)
- Neighborhood highlights (schools, proximity, amenities)
- Open house date/time (optional)
- Photo URLs (optional — for social post context)

### Output — 8 Content Types

| # | Content Type | What Claude generates | Approx length |
|---|---|---|---|
| 1 | MLS Description | Professional, compelling property description. Tone-matched to price point. | 200-300 words |
| 2 | Instagram Caption | Engaging caption with hashtags + lifestyle hook. | 100-150 words + hashtags |
| 3 | Facebook Post | Longer-form with property details + neighborhood + CTA. | 150-250 words |
| 4 | TikTok/Reels Script | 30-60 second video script with shot-by-shot guide. | 100-200 words with markers |
| 5 | Email Campaign | "Just Listed" email with subject line options + property highlights + CTA. | 200-300 words |
| 6 | Open House Flyer | Property details, open house date/time, agent info. Clean layout copy. | 100-150 words |
| 7 | Follow-up Sequence | 3-email series: thank you → property highlights → urgency/CTA. | 3 × 100-150 words |
| 8 | Virtual Tour Script | Room-by-room narration talking points for video walkthrough. | 200-300 words |

### Generation approach

One Claude API call generates ALL 8 content types in a single structured JSON response. The system prompt includes the agent's branding and the property data. Claude returns each content type as a separate field. Uses prompt caching for the system prompt.

Model: Claude Haiku for speed and cost (content generation doesn't need Sonnet-level reasoning). Fallback to Sonnet if output quality is low.

---

## 4. UI

### Listing Studio Page (`/listings`)

**Header:** "Listing Studio" + "Create Content" button

**Content library (main view):**
- List of previously generated content sets
- Each row: property address, price, date created, content type badges showing what was generated
- Click → view/edit content for that listing
- Search by address

### Create Content Page (`/listings/new`)

**Property input form:**
- "Pull from Deal" dropdown — selects an existing deal, auto-populates address, price, beds/baths from deal data
- OR manual entry fields
- Key features textarea
- Neighborhood highlights textarea
- Open house date/time (optional)
- "Generate All Content" button

**After generation → redirect to `/listings/[id]`**

### Content View Page (`/listings/[id]`)

**Tab bar:** MLS | Instagram | Facebook | TikTok | Email | Flyer | Follow-up | Tour Script

**Each tab shows:**
- Generated text in a styled preview
- "Copy" button (copies to clipboard)
- "Regenerate" button (re-runs Claude for just this content type)
- Editable textarea (agent can tweak the generated text)
- Save button (persists edits)

**Branding preview:** At the top, shows agent name + brokerage as it will appear in the content.

### Jarvis Voice Actions (3 new)

- `CREATE_LISTING_CONTENT` — "Write an Instagram post for my listing on Dyer Street." Pulls deal data, generates specific content type, returns it via voice.
- `GET_LISTING_CONTENT` — "Show me the MLS description for the Desert Wind listing." Reads back saved content.
- `REGENERATE_CONTENT` — "Rewrite the Facebook post for Cabana Del Sol, make it more luxury." Regenerates with style instruction.

---

## 5. Database

### listing_content table

```sql
create table public.listing_content (
  id uuid primary key default uuid_generate_v4(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  user_id uuid not null references public.users(id),
  deal_id uuid references public.deals(id),

  -- Property input data
  property_address text not null,
  property_data jsonb not null default '{}',

  -- Generated content (each nullable — can generate individually)
  mls_description text,
  instagram_caption text,
  facebook_post text,
  tiktok_script text,
  email_campaign text,
  flyer_copy text,
  followup_sequence text,
  tour_script text,

  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index idx_listing_content_org on public.listing_content(organization_id);
create index idx_listing_content_deal on public.listing_content(deal_id);
```

RLS: organization isolation via `user_org_id()`.

---

## 6. What Ships Now vs. Later

### Ships Now
- Branding fields in Settings → Profile
- listing_content table (migration)
- Property input form (manual + pull from deal)
- Claude generates all 8 content types in one call
- Tabbed content view with copy/edit/regenerate
- Content library listing
- 3 Jarvis voice actions

### Ships Later
- Image upload for social posts (Supabase Storage)
- Canva integration for flyer templates
- Direct social media posting (Instagram/Facebook API)
- Email sending integration (send campaign from within Listing Studio)
- QR code generation for open house sign-in sheets
- Content performance tracking (which posts got engagement)

---

## 7. Success Criteria

1. Agent enters property details for a $350K home on Dyer Street → clicks "Generate All" → 8 tabs of branded content appear in seconds
2. MLS description is professional, mentions the agent's brokerage and tagline
3. Instagram caption has relevant hashtags and the agent's handle
4. Agent copies content and pastes into social media — ready to post
5. Agent edits the flyer copy, saves it, comes back later — edits persisted
6. Agent says "Hey Jarvis, write an Instagram post for my Dyer Street listing" → gets branded caption via voice
7. Branding settings persist and appear in all generated content
