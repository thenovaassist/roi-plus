-- Census's CRM researcher: one row per research pass. data holds what the team's CRM key can do and the
-- route each agent takes on this CRM (book in the CRM, text through Twilio, poll or webhooks, MLS feed or none).
create table if not exists workforce.crm_profile (
  id               text primary key,
  organization_id  text not null references public.organizations(slug) on delete cascade on update cascade,
  generated_at     timestamptz,
  crm              text,
  data             jsonb,
  summary          text
);
create index if not exists ix_wf_crm_profile on workforce.crm_profile(organization_id, generated_at);

-- Same read policy as every workforce table (00011). Guarded so a bare test database without 00011 still loads.
do $$
begin
  if exists (select 1 from pg_proc p join pg_namespace n on n.oid = p.pronamespace
             where n.nspname = 'workforce' and p.proname = 'my_org_slug') then
    alter table workforce.crm_profile enable row level security;
    grant select on workforce.crm_profile to authenticated;
    drop policy if exists org_read on workforce.crm_profile;
    create policy org_read on workforce.crm_profile for select to authenticated
      using (organization_id = workforce.my_org_slug());
  end if;
end $$;
