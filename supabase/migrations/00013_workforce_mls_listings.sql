-- The team's copy of its licensed MLS feed (RESO Web API), kept by Scout's sync. Read-only data from the MLS;
-- only written when integrations.mls.cache is true (the license allows a local copy). Jarvis reads it in the app.
create table if not exists workforce.mls_listings (
  organization_id  text not null references public.organizations(slug) on delete cascade on update cascade,
  listing_key      text not null,
  listing_id       text,
  status           text,
  price            numeric,
  close_price      numeric,
  close_date       date,
  beds             numeric,
  baths            numeric,
  sqft             numeric,
  year_built       integer,
  property_type    text,
  city             text,
  zip              text,
  address          text,
  modified_at      timestamptz,
  days_on_market   integer,
  latitude         double precision,
  longitude        double precision,
  original_price   numeric,
  synced_at        timestamptz,
  primary key (organization_id, listing_key)
);
create index if not exists ix_wf_mls_search on workforce.mls_listings(organization_id, status, price);
create index if not exists ix_wf_mls_zip on workforce.mls_listings(organization_id, zip);
create index if not exists ix_wf_mls_geo on workforce.mls_listings(organization_id, latitude, longitude);

do $$
begin
  if exists (select 1 from pg_proc p join pg_namespace n on n.oid = p.pronamespace
             where n.nspname = 'workforce' and p.proname = 'my_org_slug') then
    alter table workforce.mls_listings enable row level security;
    grant select on workforce.mls_listings to authenticated;
    drop policy if exists org_read on workforce.mls_listings;
    create policy org_read on workforce.mls_listings for select to authenticated
      using (organization_id = workforce.my_org_slug());
  end if;
end $$;
