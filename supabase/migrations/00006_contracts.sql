-- Contract templates (TREC form library)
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

-- Contract instances (filled forms)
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

-- Signature requests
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

-- Audit log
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

-- Indexes
create index idx_contracts_org on public.contract_documents(organization_id, status);
create index idx_contracts_deal on public.contract_documents(deal_id);
create index idx_signatures_contract on public.contract_signatures(contract_id);
create index idx_signatures_token on public.contract_signatures(signing_token);
create index idx_audit_contract on public.contract_audit_log(contract_id, created_at);

-- RLS
alter table public.contract_templates enable row level security;
alter table public.contract_documents enable row level security;
alter table public.contract_signatures enable row level security;
alter table public.contract_audit_log enable row level security;

create policy "templates_read_all" on public.contract_templates for select using (true);
create policy "contracts_org_isolation" on public.contract_documents for all using (organization_id = public.user_org_id());
create policy "signatures_via_contract" on public.contract_signatures for all using (contract_id in (select id from public.contract_documents where organization_id = public.user_org_id()));
create policy "audit_via_contract" on public.contract_audit_log for all using (contract_id in (select id from public.contract_documents where organization_id = public.user_org_id()));

-- Updated_at trigger
create trigger set_updated_at before update on public.contract_documents for each row execute function public.update_updated_at();

-- Seed 5 TREC templates
-- Template 1: One to Four Family Residential Contract (Resale) TREC 20-18
insert into public.contract_templates (id, title, trec_number, category, version, sections, default_values, auto_attach_rules, sort_order) values
('trec_20_18', 'One to Four Family Residential Contract (Resale)', '20-18', 'contract', '2025-01',
'[
  {"id":"parties","title":"1. Parties","fields":[
    {"id":"buyer_name","label":"Buyer","type":"text","required":true,"width":"half","auto_fill_from":"contact.full_name"},
    {"id":"seller_name","label":"Seller","type":"text","required":true,"width":"half"}
  ]},
  {"id":"property","title":"2. Property","fields":[
    {"id":"address","label":"Street Address","type":"text","required":true,"width":"full","auto_fill_from":"deal.property_address"},
    {"id":"city","label":"City","type":"text","required":true,"width":"third","auto_fill_from":"deal.city"},
    {"id":"county","label":"County","type":"text","width":"third"},
    {"id":"state","label":"State","type":"text","width":"sixth","default_value":"Texas"},
    {"id":"zip","label":"Zip","type":"text","width":"sixth","auto_fill_from":"deal.zip"},
    {"id":"legal_description","label":"Legal Description (Lot/Block/Addition)","type":"textarea","width":"full"}
  ]},
  {"id":"sales_price","title":"3. Sales Price","fields":[
    {"id":"total_price","label":"Total Sales Price","type":"currency","required":true,"auto_fill_from":"deal.contract_price"},
    {"id":"financing_type","label":"Financing","type":"select","required":true,"options":[
      {"value":"third_party","label":"Third Party Financing (conventional, FHA, VA)"},
      {"value":"seller_financing","label":"Seller Financing"},
      {"value":"assumption","label":"Loan Assumption"},
      {"value":"cash","label":"Cash (no financing)"}
    ]},
    {"id":"loan_amount","label":"Loan Amount","type":"currency"},
    {"id":"down_payment","label":"Down Payment","type":"currency"}
  ]},
  {"id":"earnest_money","title":"4. Earnest Money","fields":[
    {"id":"earnest_amount","label":"Earnest Money Amount","type":"currency","required":true,"default_value":1000},
    {"id":"title_company","label":"Title Company / Escrow Agent","type":"text","required":true},
    {"id":"title_company_address","label":"Title Company Address","type":"text"}
  ]},
  {"id":"option","title":"5. Option Period","fields":[
    {"id":"option_fee","label":"Option Fee","type":"currency","required":true,"default_value":500},
    {"id":"option_days","label":"Option Period (days)","type":"number","required":true,"default_value":7,"help_text":"Buyer has this many days to terminate for any reason"}
  ]},
  {"id":"title","title":"6. Title Policy and Survey","fields":[
    {"id":"title_policy_paid_by","label":"Title Policy Paid By","type":"select","options":[
      {"value":"seller","label":"Seller"},
      {"value":"buyer","label":"Buyer"},
      {"value":"split","label":"Split equally"}
    ],"default_value":"seller"},
    {"id":"survey_required","label":"Survey Required","type":"checkbox","default_value":true},
    {"id":"existing_survey_accepted","label":"Existing Survey Acceptable","type":"checkbox"}
  ]},
  {"id":"property_condition","title":"7. Property Condition","fields":[
    {"id":"as_is","label":"Property Sold As-Is","type":"checkbox","default_value":false,"help_text":"Seller makes no warranties about condition"},
    {"id":"seller_repairs","label":"Seller to Complete Repairs","type":"textarea","help_text":"List any agreed repairs"},
    {"id":"home_warranty","label":"Home Warranty","type":"checkbox","default_value":false},
    {"id":"warranty_paid_by","label":"Warranty Paid By","type":"select","options":[
      {"value":"seller","label":"Seller"},
      {"value":"buyer","label":"Buyer"}
    ]},
    {"id":"warranty_amount","label":"Warranty Budget","type":"currency"}
  ]},
  {"id":"closing","title":"8. Closing","fields":[
    {"id":"closing_date","label":"Closing Date","type":"date","required":true,"auto_fill_from":"deal.projected_close_date"},
    {"id":"possession_date","label":"Possession Date","type":"select","options":[
      {"value":"closing","label":"Upon closing and funding"},
      {"value":"other","label":"Other (specify)"}
    ],"default_value":"closing"},
    {"id":"closing_costs_paid_by_seller","label":"Seller Contribution to Closing Costs","type":"currency","default_value":0,"help_text":"Amount seller contributes to buyer closing costs"}
  ]},
  {"id":"special_provisions","title":"9. Special Provisions","fields":[
    {"id":"special_provisions_text","label":"Special Provisions","type":"textarea","width":"full","help_text":"Additional terms not covered by standard contract or addenda"}
  ]},
  {"id":"execution","title":"10. Execution","fields":[
    {"id":"effective_date","label":"Effective Date","type":"date"},
    {"id":"broker_name","label":"Listing Broker/Agent","type":"text","auto_fill_from":"user.full_name"},
    {"id":"broker_license","label":"License Number","type":"text","auto_fill_from":"user.license_number"}
  ]}
]'::jsonb,
'{"state":"Texas","option_days":7,"earnest_amount":1000,"option_fee":500,"title_policy_paid_by":"seller","possession_date":"closing"}'::jsonb,
'[
  {"condition":"financing_type != ''cash''","addendum_id":"trec_40_11","message":"Third Party Financing Addendum required for non-cash purchases"},
  {"condition":"hoa_exists == true","addendum_id":"trec_36_10","message":"POA Addendum required for HOA properties"}
]'::jsonb,
1),

-- Template 2: Third Party Financing Addendum
('trec_40_11', 'Third Party Financing Addendum', '40-11', 'addendum', '2025-01',
'[
  {"id":"financing_details","title":"Financing Details","fields":[
    {"id":"loan_type","label":"Type of Financing","type":"select","required":true,"options":[
      {"value":"conventional","label":"Conventional"},
      {"value":"fha","label":"FHA"},
      {"value":"va","label":"VA"},
      {"value":"usda","label":"USDA"}
    ]},
    {"id":"loan_amount","label":"Loan Amount","type":"currency","required":true},
    {"id":"interest_rate_not_to_exceed","label":"Interest Rate Not to Exceed (%)","type":"number"},
    {"id":"loan_term_years","label":"Loan Term (years)","type":"number","default_value":30},
    {"id":"financing_approval_days","label":"Days for Financing Approval","type":"number","required":true,"default_value":21},
    {"id":"buyer_preapproved","label":"Buyer Has Been Pre-Approved","type":"checkbox","default_value":false},
    {"id":"lender_name","label":"Lender Name","type":"text"},
    {"id":"lender_contact","label":"Lender Contact","type":"text"}
  ]}
]'::jsonb, '{}'::jsonb, '[]'::jsonb, 2),

-- Template 3: Seller's Disclosure Notice
('trec_55_0', 'Seller''s Disclosure Notice', '55-0', 'notice', '2025-01',
'[
  {"id":"property_info","title":"Property Information","fields":[
    {"id":"year_built","label":"Year Built","type":"number"},
    {"id":"foundation_type","label":"Foundation Type","type":"select","options":[
      {"value":"slab","label":"Slab"},
      {"value":"pier_beam","label":"Pier & Beam"},
      {"value":"basement","label":"Basement"}
    ]},
    {"id":"roof_type","label":"Roof Type","type":"text"},
    {"id":"roof_age","label":"Approximate Roof Age (years)","type":"number"}
  ]},
  {"id":"systems","title":"Systems & Appliances","fields":[
    {"id":"hvac_type","label":"HVAC System","type":"text"},
    {"id":"hvac_age","label":"HVAC Age (years)","type":"number"},
    {"id":"water_heater_type","label":"Water Heater Type","type":"text"},
    {"id":"appliances_included","label":"Appliances Included","type":"textarea","help_text":"List all appliances that convey with the property"}
  ]},
  {"id":"known_issues","title":"Known Defects or Issues","fields":[
    {"id":"foundation_issues","label":"Foundation Problems","type":"checkbox","default_value":false},
    {"id":"roof_leaks","label":"Roof Leaks","type":"checkbox","default_value":false},
    {"id":"plumbing_issues","label":"Plumbing Issues","type":"checkbox","default_value":false},
    {"id":"electrical_issues","label":"Electrical Issues","type":"checkbox","default_value":false},
    {"id":"termite_damage","label":"Termite/Pest Damage","type":"checkbox","default_value":false},
    {"id":"flooding_history","label":"History of Flooding","type":"checkbox","default_value":false},
    {"id":"other_issues","label":"Other Known Issues","type":"textarea"}
  ]}
]'::jsonb, '{}'::jsonb, '[]'::jsonb, 3),

-- Template 4: POA/HOA Addendum
('trec_36_10', 'Addendum for Property Subject to Mandatory Membership in a Property Owners Association', '36-10', 'addendum', '2025-01',
'[
  {"id":"hoa_info","title":"Property Owners Association Information","fields":[
    {"id":"hoa_name","label":"Association Name","type":"text","required":true},
    {"id":"hoa_fees_monthly","label":"Monthly Assessment","type":"currency","required":true},
    {"id":"hoa_transfer_fee","label":"Transfer Fee","type":"currency"},
    {"id":"hoa_paid_by","label":"Transfer Fee Paid By","type":"select","options":[
      {"value":"seller","label":"Seller"},
      {"value":"buyer","label":"Buyer"}
    ],"default_value":"seller"},
    {"id":"resale_cert_required","label":"Resale Certificate Required","type":"checkbox","default_value":true},
    {"id":"hoa_docs_deadline","label":"Days for HOA Documents","type":"number","default_value":7}
  ]}
]'::jsonb, '{}'::jsonb, '[]'::jsonb, 4),

-- Template 5: Non-Realty Items Addendum
('trec_57_0', 'Non-Realty Items Addendum', '57-0', 'addendum', '2025-01',
'[
  {"id":"items","title":"Non-Realty Items to Convey","fields":[
    {"id":"refrigerator","label":"Refrigerator","type":"checkbox","default_value":false},
    {"id":"washer","label":"Washer","type":"checkbox","default_value":false},
    {"id":"dryer","label":"Dryer","type":"checkbox","default_value":false},
    {"id":"microwave","label":"Microwave","type":"checkbox","default_value":false},
    {"id":"window_treatments","label":"Window Treatments","type":"checkbox","default_value":false},
    {"id":"outdoor_furniture","label":"Outdoor Furniture/Equipment","type":"checkbox","default_value":false},
    {"id":"storage_shed","label":"Storage Shed/Building","type":"checkbox","default_value":false},
    {"id":"security_system","label":"Security System","type":"checkbox","default_value":false},
    {"id":"other_items","label":"Other Items","type":"textarea","help_text":"List any additional non-realty items that will convey with the property"}
  ]}
]'::jsonb, '{}'::jsonb, '[]'::jsonb, 5);
