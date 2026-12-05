-- ============================================================
-- MIGRATION 00011 — Workforce row-level security (Supabase only)
-- Workers connect with the service role and bypass RLS.
-- App users (team leads, agents) can READ their own team's rows,
-- so the dashboard, live floor and review queue work from the browser.
-- Writes from the app go through API routes that insert events or
-- review decisions, never straight into these tables.
-- ============================================================

create or replace function workforce.my_org_slug() returns text
language sql stable security definer set search_path = public as $$
  select o.slug
  from public.users u join public.organizations o on o.id = u.organization_id
  where u.id = auth.uid()
$$;

grant usage on schema workforce to authenticated;

do $$
declare t text;
begin
  foreach t in array array['contacts','messages','facts','events','proposals','outbox','handoffs','offers','seen','audit','usage','outreach_runs','crm_map']
  loop
    execute format('alter table workforce.%I enable row level security', t);
    execute format('grant select on workforce.%I to authenticated', t);
    execute format('drop policy if exists org_read on workforce.%I', t);
    execute format('create policy org_read on workforce.%I for select to authenticated using (organization_id = workforce.my_org_slug())', t);
  end loop;
end $$;

alter table workforce.switches enable row level security;
grant select on workforce.switches to authenticated;
drop policy if exists org_read on workforce.switches;
create policy org_read on workforce.switches for select to authenticated
  using (organization_id in (workforce.my_org_slug(), '*'));

-- Link to the app's contacts once both sides exist.
alter table workforce.contacts
  drop constraint if exists workforce_contacts_crm_contact_fk,
  add constraint workforce_contacts_crm_contact_fk
  foreign key (crm_contact_id) references public.contacts(id) on delete set null;
