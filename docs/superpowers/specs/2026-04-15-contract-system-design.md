# Contract System + E-Signatures — Design Spec

**Date:** 2026-04-15
**Status:** Approved
**Author:** Brainstorming session — Claude + Chato

---

## 1. Overview

Built-in contract system with official TREC form templates, voice-to-contract via Jarvis, and native e-signatures — no third-party signing service needed. Agent says "write up an offer for the Garcias at 390K" → Jarvis fills the contract → agent reviews → sends for e-signature → buyer/seller signs on their phone → deal is live.

Three subsystems:
1. **Contract Templates** — TREC form library stored as JSON field definitions. Template-driven: adding a new form = one database insert.
2. **Contract Builder** — Web form for filling out contracts. Smart defaults from deals/contacts. Jarvis voice filling.
3. **E-Signature Engine** — Built-in signing: HTML Canvas signature capture, public signing pages, audit trail, multi-signer routing. Zero per-document cost.

---

## 2. TREC Form Library

### MVP Forms (5)

| Form | TREC # | Usage |
|---|---|---|
| One to Four Family Residential (Resale) | 20-18 | 90% of deals |
| Third Party Financing Addendum | 40-11 | Every financed deal |
| Seller's Disclosure Notice | 55-0 | Every resale |
| POA/HOA Addendum | 36-10 | Any HOA property |
| Non-Realty Items Addendum | 57-0 | Appliances, fixtures staying |

### Full Library (add incrementally — data-only, no code changes)

**Contracts (7):** Residential Resale (20-18), Condo (30-17), New Home Completed (24-19), New Home Incomplete (23-19), Unimproved Property (9-17), Farm & Ranch (25-16), Amendment (39-10)

**Addenda (23):** Third Party Financing (40-11), Seller's Disclosure (55-0), Lead-Based Paint (OP-L), POA (36-10), Non-Realty Items (57-0), Sale of Other Property (10-6), Back-Up Contract (11-8), Appraisal Termination (49-1), Seller Financing (26-8), Loan Assumption (41-3), Buyer's Temp Lease (16-7), Seller's Temp Lease (15-7), Hydrostatic Testing (48-1), Mineral Reservation (44-3), Short Sale (45-2), 1031 Exchange (60-0), Fixture Leases (52-1), Residential Leases (51-1), Coastal Area (33-2), Propane Gas (47-0), VA Release (12-3), Improvement District (53-0), Environmental/Wetlands (28-2)

**Notices (3):** Buyer's Termination (38-8), Seller's Termination (50-0), Notice to Prospective Buyer (58-0)

### Template Structure

Each form is stored as a JSON template defining sections and fields:

```typescript
interface ContractTemplate {
  id: string;                    // "trec_20_18"
  title: string;                 // "One to Four Family Residential Contract (Resale)"
  trec_number: string;           // "20-18"
  category: "contract" | "addendum" | "notice";
  version: string;               // "2025-01"
  sections: TemplateSection[];   // JSON array of sections + fields
  default_values: Record<string, unknown>;
  auto_attach_rules: AutoAttachRule[];
  is_active: boolean;
}

interface TemplateSection {
  id: string;                    // "parties"
  title: string;                 // "1. Parties"
  fields: TemplateField[];
}

interface TemplateField {
  id: string;                    // "buyer_name"
  label: string;                 // "Buyer"
  type: "text" | "textarea" | "number" | "date" | "select" | "checkbox" | "radio" | "currency" | "phone" | "address";
  required: boolean;
  placeholder?: string;
  options?: { value: string; label: string }[];  // for select/radio
  default_value?: unknown;
  width?: "full" | "half" | "third";            // layout hint
  help_text?: string;
  auto_fill_from?: string;       // "deal.property_address", "contact.full_name", "user.full_name"
}

interface AutoAttachRule {
  condition: string;             // "financing_type != cash"
  addendum_id: string;           // "trec_40_11"
  message: string;               // "Third Party Financing Addendum required for non-cash purchases"
}
```

**Adding a new form = INSERT one row.** The UI renders any template dynamically from the JSON field definitions.

---

## 3. Contract Builder

### Creating a Contract

**URL:** `/contracts/new`

**Step 1 — Select Template:**
- Grid of available contract forms
- Most common (Residential Resale) highlighted
- Agent clicks one → proceeds to form

**Step 2 — Smart Fill:**
Before showing the empty form, ROI+ pre-fills what it can:
- If linked to a deal: property address, price, buyer/seller names from deal + contacts
- Agent info: name, brokerage, license number from branding settings
- Common defaults: "as-is" condition, standard option period (7 days), standard earnest money ($1,000)

**Step 3 — Fill the Form:**
- Web form matching the template's sections
- Each section collapsible (agent focuses on one at a time)
- Required fields highlighted
- Validation on save (missing required fields flagged)
- Auto-save draft every 30 seconds

**Step 4 — Addenda Suggestions:**
- Based on what the agent fills in, ROI+ suggests addenda:
  - Financing type = conventional → "Attach Third Party Financing Addendum?"
  - HOA exists → "Attach POA Addendum?"
  - Appliances staying → "Attach Non-Realty Items?"
- Agent clicks "Attach" → addendum form opens inline below the main contract

**Step 5 — Review:**
- Full contract preview (read-only, formatted like the official document)
- Agent reviews all fields
- "Edit" to go back to form
- "Send for Signature" to proceed

### Voice-to-Contract (Jarvis)

Agent speaks naturally:
```
"Hey Jarvis, write up an offer for the Garcias at 390K on
 6724 Cabana Del Sol, option period 10 days, close in 45,
 earnest money 5 thousand, option fee 500, conventional financing"
```

Jarvis:
1. Identifies contract type (Residential Resale)
2. Resolves buyer (Garcia → contact lookup)
3. Resolves property (Cabana Del Sol → deal/prospect lookup)
4. Extracts: price=$390K, option=10 days, close=45 days, earnest=$5K, option_fee=$500, financing=conventional
5. Creates a contract draft with all extracted fields filled
6. Asks for anything missing: "Who's the seller? And which title company?"
7. Returns: "Draft created. Review at /contracts/[id]."

New Jarvis actions:
- `CREATE_CONTRACT` — Create contract from voice. Required fields gathered conversationally.
- `GET_CONTRACT_STATUS` — "What's the status on the Garcia offer?"
- `SEND_FOR_SIGNATURE` — "Send the Garcia offer for signature"

---

## 4. E-Signature Engine (Built-in)

### Signing Flow

```
Agent clicks "Send for Signature"
  → Selects signers (name + email for each)
  → Each signer gets a unique signing link (token-based, no login)
  → Signer opens link on phone/desktop
  → Reviews contract section by section
  → Draws signature on HTML Canvas (finger/mouse)
  → Types initials for initial fields
  → Date auto-fills
  → Clicks "Sign & Submit"
  → System records: signature image, timestamp, IP, user agent
  → Next signer notified (if multi-signer)
  → When all sign → status = "Fully Executed"
  → Signed copy stored, agent notified
  → Deal milestone auto-completes: "Contract Executed ✓"
```

### Public Signing Page

**URL:** `/sign/[token]` — public, no auth required

- Token is unique per signer, expires in 7 days
- Agent branding at top (name, logo, brokerage)
- Contract displayed section by section (collapsible, easy to read on mobile)
- Highlighted signature/initial/date fields with bright borders
- **Signature capture:** HTML Canvas element
  - Touch support for mobile (draw with finger)
  - Mouse support for desktop
  - "Clear" to redo
  - Saves as PNG image
- **Initials capture:** smaller canvas or typed
- **Date fields:** auto-filled with signing date
- "Sign & Submit" button (disabled until all required fields filled)
- After signing: confirmation page + "Download Signed Copy" button
- All interactions logged for audit trail

### Audit Trail

Every action is recorded:

```
contract_audit_log:
  - contract_id
  - signer_id (FK to contract_signatures)
  - action: "link_opened" | "document_viewed" | "section_viewed" | "signature_drawn" | "initials_drawn" | "submitted"
  - timestamp
  - ip_address
  - user_agent
```

This audit trail is legally sufficient under the ESIGN Act. It proves:
- **Intent to sign** — signer clicked "Sign & Submit"
- **Association** — signature linked to specific document
- **Attribution** — email + IP + timestamp identifies the signer
- **Retention** — signed document + audit log stored permanently

### Multi-Signer Routing

- Agent defines signing order: buyer first, then seller (or simultaneous)
- Each signer gets their own token + link
- Status tracked per signer: pending → viewed → signed
- Agent dashboard shows: "Buyer ✓ Signed | Seller ⏳ Pending"
- Automatic reminders: 24hr and 48hr if not signed
- Agent can resend link or cancel

---

## 5. Offer Presentation (Listing Agent View)

When a listing agent receives multiple offers, ROI+ presents them in a clean comparison view — like [Present My Offer](https://presentmyoffer.com/) but native.

**URL:** `/contracts/compare?deal_id=[id]`

**Side-by-side comparison:**
- Each offer as a column
- Key fields highlighted: price, earnest money, option period, financing type, close date, contingencies
- Color-coded: highest price = green, lowest = red
- Agent can share this view with the seller via a public link (like client portal)

**Seller-facing offer presentation:**
- Public URL (no login): `/offers/[deal_slug]`
- Clean, branded view showing all offers the listing agent has received
- Seller can see the comparison but cannot modify
- Agent controls which offers are visible to seller

---

## 6. Database

### contract_templates

```sql
create table public.contract_templates (
  id text primary key,
  title text not null,
  trec_number text,
  category text not null check (category in ('contract', 'addendum', 'notice')),
  version text not null default '2025-01',
  sections jsonb not null default '[]',
  default_values jsonb default '{}',
  auto_attach_rules jsonb default '[]',
  sort_order int not null default 0,
  is_active boolean not null default true,
  created_at timestamptz not null default now()
);
```

### contract_documents

```sql
create table public.contract_documents (
  id uuid primary key default uuid_generate_v4(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  user_id uuid not null references public.users(id),
  deal_id uuid references public.deals(id),
  template_id text not null references public.contract_templates(id),
  title text not null,
  status text not null default 'draft' check (status in ('draft', 'sent', 'partially_signed', 'executed', 'cancelled', 'expired')),
  field_values jsonb not null default '{}',
  attached_addenda text[] default '{}',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
```

### contract_signatures

```sql
create table public.contract_signatures (
  id uuid primary key default uuid_generate_v4(),
  contract_id uuid not null references public.contract_documents(id) on delete cascade,
  signer_name text not null,
  signer_email text not null,
  signer_phone text,
  signer_role text not null check (signer_role in ('buyer', 'seller', 'buyer_agent', 'seller_agent', 'other')),
  signing_token text unique not null,
  token_expires_at timestamptz not null,
  signature_image_url text,
  initials_image_url text,
  signed_at timestamptz,
  ip_address text,
  user_agent text,
  status text not null default 'pending' check (status in ('pending', 'viewed', 'signed', 'expired')),
  created_at timestamptz not null default now()
);
```

### contract_audit_log

```sql
create table public.contract_audit_log (
  id uuid primary key default uuid_generate_v4(),
  contract_id uuid not null references public.contract_documents(id) on delete cascade,
  signer_id uuid references public.contract_signatures(id),
  action text not null,
  ip_address text,
  user_agent text,
  metadata jsonb default '{}',
  created_at timestamptz not null default now()
);
```

RLS: contract_documents and contract_signatures scoped to organization. contract_templates readable by all. Signing pages use service role client (public, token-authenticated).

---

## 7. What Ships Now vs. Later

### Ships Now
- 4 database tables (templates, documents, signatures, audit log)
- 5 TREC form templates seeded (Residential Resale + 4 most-used addenda)
- Contract builder web form (template-driven, auto-fill from deals)
- Contract preview/review page
- E-signature engine: signing links, HTML Canvas signature capture, audit trail
- Public signing page (mobile-friendly)
- Multi-signer support (buyer + seller)
- Contract status tracking (draft → sent → signed → executed)
- Jarvis voice actions: CREATE_CONTRACT, GET_CONTRACT_STATUS, SEND_FOR_SIGNATURE
- Auto-complete deal milestone on execution
- Smart addendum suggestions

### Ships Later
- Remaining 28 TREC forms (data-only additions)
- Offer comparison/presentation view (listing agent multi-offer)
- Seller-facing offer presentation page
- PDF export of signed contracts
- Automatic signature reminders (24hr, 48hr)
- Contract amendment workflow
- Template version management
- Signing order enforcement (sequential vs. simultaneous)

---

## 8. Success Criteria

1. Agent says "Hey Jarvis, write up an offer for the Garcias at 390K on Cabana Del Sol" → Jarvis asks follow-ups → draft contract created with all fields filled
2. Agent reviews contract in web form → all sections match TREC 20-18 structure
3. Agent clicks "Send for Signature" → selects buyer and seller → signing links sent
4. Buyer opens link on phone → sees branded contract → signs with finger on Canvas → confirms
5. Seller receives link → signs → contract status updates to "Fully Executed"
6. Agent sees "Contract Executed ✓" on deal timeline
7. Audit trail shows: who signed, when, from what IP, with what device
8. Zero cost per signature — no third-party API dependency

Sources:
- [TREC Official Forms](https://www.trec.texas.gov/agency-information/contracts)
- [Jointly — Offer Writing](https://jointly.com/draft-offers-faster)
- [Present My Offer](https://presentmyoffer.com/)
