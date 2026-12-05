create table public.listing_content (
  id uuid primary key default uuid_generate_v4(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  user_id uuid not null references public.users(id),
  deal_id uuid references public.deals(id),
  property_address text not null,
  property_data jsonb not null default '{}',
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

alter table public.listing_content enable row level security;

create policy "listing_content_org_isolation" on public.listing_content
  for all using (organization_id = public.user_org_id());

create trigger set_updated_at before update on public.listing_content for each row execute function public.update_updated_at();
