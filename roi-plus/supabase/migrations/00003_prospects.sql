-- Prospects table — potential sellers identified by the prospecting engine
create table public.prospects (
  id uuid primary key default uuid_generate_v4(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  agent_id uuid not null references public.users(id),

  -- Owner info
  owner_first_name text not null,
  owner_last_name text,
  owner_phone text,
  owner_email text,

  -- Property info
  property_address text not null,
  city text,
  state text,
  zip text,
  estimated_value numeric(12, 2),
  estimated_equity numeric(12, 2),
  equity_percent numeric(5, 2),
  ownership_years numeric(4, 1),
  property_type text,
  bedrooms int,
  bathrooms numeric(3, 1),
  sqft int,
  year_built int,
  last_sale_date date,
  last_sale_price numeric(12, 2),

  -- Prospecting metadata
  source text not null check (source in ('expired', 'fsbo', 'pre_foreclosure', 'equity_search', 'absentee', 'manual', 'csv')),
  motivation_signals text[] default '{}',
  prospect_score int default 0 check (prospect_score >= 0 and prospect_score <= 100),
  stage text not null default 'new' check (stage in ('new', 'researching', 'outreach', 'responded', 'appointment', 'converting', 'archived')),

  -- Outreach tracking
  outreach_status text default 'pending' check (outreach_status in ('pending', 'drafted', 'approved', 'sent', 'replied', 'no_response')),
  outreach_count int not null default 0,
  last_outreach_at timestamptz,
  next_outreach_at timestamptz,
  response_intent text,
  drafted_message text,

  -- AI + enrichment
  ai_summary text,
  raw_property_data jsonb default '{}',
  external_data_id text,

  -- Conversion
  converted_contact_id uuid references public.contacts(id),
  converted_deal_id uuid references public.deals(id),

  -- DNC
  do_not_contact boolean not null default false,

  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index idx_prospects_org_stage on public.prospects(organization_id, stage);
create index idx_prospects_score on public.prospects(prospect_score desc);
create index idx_prospects_outreach on public.prospects(organization_id, outreach_status, next_outreach_at);
create index idx_prospects_source on public.prospects(organization_id, source);

-- Prospect outreach log
create table public.prospect_outreach (
  id uuid primary key default uuid_generate_v4(),
  prospect_id uuid not null references public.prospects(id) on delete cascade,
  direction text not null check (direction in ('outbound', 'inbound')),
  channel text not null check (channel in ('text', 'email', 'call')),
  content text not null,
  status text not null default 'sent' check (status in ('drafted', 'approved', 'sent', 'delivered', 'failed', 'received')),
  response_intent text,
  sent_at timestamptz,
  created_at timestamptz not null default now()
);

create index idx_outreach_prospect on public.prospect_outreach(prospect_id, created_at desc);

-- RLS
alter table public.prospects enable row level security;
alter table public.prospect_outreach enable row level security;

create policy "prospects_org_isolation" on public.prospects
  for all using (organization_id = public.user_org_id());

create policy "outreach_via_prospect" on public.prospect_outreach
  for all using (
    prospect_id in (select id from public.prospects where organization_id = public.user_org_id())
  );

-- Updated_at triggers
create trigger set_updated_at before update on public.prospects for each row execute function public.update_updated_at();
