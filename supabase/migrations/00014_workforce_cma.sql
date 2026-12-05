-- On-the-fly CMAs: Jarvis asks, a worker builds it from the licensed MLS copy, Guardian and Courier email it.
-- The app never writes workforce tables directly: it calls request_cma() / send_cma(), which file the request
-- for the caller's own team only and wake the workers with an event.

create table if not exists workforce.cma_reports (
  id               text primary key,
  organization_id  text not null references public.organizations(slug) on delete cascade on update cascade,
  requested_by     text,
  requested_at     timestamptz,
  address          text,
  request          jsonb,
  status           text not null default 'requested' check (status in ('requested','ready','needs_info','failed')),
  data             jsonb,
  summary          text,
  pdf              bytea,
  pdf_name         text,
  ready_at         timestamptz
);
create index if not exists ix_wf_cma_org on workforce.cma_reports(organization_id, requested_at desc);

do $$
begin
  if exists (select 1 from pg_proc p join pg_namespace n on n.oid = p.pronamespace
             where n.nspname = 'workforce' and p.proname = 'my_org_slug') then
    alter table workforce.cma_reports enable row level security;
    grant select on workforce.cma_reports to authenticated;
    drop policy if exists org_read on workforce.cma_reports;
    create policy org_read on workforce.cma_reports for select to authenticated
      using (organization_id = workforce.my_org_slug());

    -- request_cma: file a CMA for the caller's team. Client emails listed here count as the agent's own instruction
    -- to send (confirmed_by = the caller); Guardian still checks suppression and content before anything goes out.
    execute $f$
    create or replace function workforce.request_cma(p_address text, p_radius_miles numeric default null,
                                                     p_specs jsonb default '{}'::jsonb, p_email_me boolean default true,
                                                     p_client_emails text[] default '{}')
    returns text language plpgsql security definer set search_path = public, workforce as $body$
    declare
      v_org text := workforce.my_org_slug();
      v_id text := 'cma_' || substr(md5(random()::text || clock_timestamp()::text), 1, 12);
      v_user record;
      v_clients text[];
    begin
      if v_org is null then raise exception 'not signed in to a team'; end if;
      if coalesce(length(trim(p_address)), 0) < 5 or length(p_address) > 200 then raise exception 'address required'; end if;
      if p_radius_miles is not null and (p_radius_miles <= 0 or p_radius_miles > 5) then raise exception 'radius must be 0 to 5 miles'; end if;
      select id, email, full_name, phone, preferences -> 'branding' as branding into v_user from public.users where id = auth.uid();
      select coalesce(array_agg(lower(trim(e))), '{}') into v_clients
        from unnest(coalesce(p_client_emails, '{}')) e where trim(e) ~ '^[^@\s]+@[^@\s]+\.[^@\s]+$';
      insert into workforce.cma_reports(id, organization_id, requested_by, requested_at, address, request, status)
      values (v_id, v_org, auth.uid()::text, now(), trim(p_address), jsonb_build_object(
        'specs', coalesce(p_specs, '{}'::jsonb), 'radius_miles', p_radius_miles, 'email_me', p_email_me,
        'client_emails', to_jsonb(v_clients),
        'confirmed_by', case when cardinality(v_clients) > 0 then auth.uid()::text end,
        'requester', jsonb_build_object('id', v_user.id, 'email', v_user.email, 'name', v_user.full_name,
                                        'phone', v_user.phone, 'branding', coalesce(v_user.branding, '{}'::jsonb))),
        'requested');
      insert into workforce.events(organization_id, type, payload, priority, status, created_at)
      values (v_org, 'cma.requested', jsonb_build_object('report_id', v_id), 2, 'pending', now());
      return v_id;
    end $body$;
    $f$;

    -- send_cma: email a finished CMA to clients the agent names now.
    execute $f$
    create or replace function workforce.send_cma(p_report_id text, p_client_emails text[])
    returns integer language plpgsql security definer set search_path = public, workforce as $body$
    declare
      v_org text := workforce.my_org_slug();
      v_clients text[];
    begin
      if not exists (select 1 from workforce.cma_reports where id = p_report_id and organization_id = v_org and status = 'ready') then
        raise exception 'no ready CMA with that id for your team';
      end if;
      select coalesce(array_agg(lower(trim(e))), '{}') into v_clients
        from unnest(coalesce(p_client_emails, '{}')) e where trim(e) ~ '^[^@\s]+@[^@\s]+\.[^@\s]+$';
      if cardinality(v_clients) = 0 then raise exception 'no valid email addresses'; end if;
      insert into workforce.events(organization_id, type, payload, priority, status, created_at)
      values (v_org, 'cma.send', jsonb_build_object('report_id', p_report_id, 'client_emails', to_jsonb(v_clients),
                                                    'confirmed_by', auth.uid()::text), 2, 'pending', now());
      return cardinality(v_clients);
    end $body$;
    $f$;

    grant execute on function workforce.request_cma(text, numeric, jsonb, boolean, text[]) to authenticated;
    grant execute on function workforce.send_cma(text, text[]) to authenticated;
  end if;
end $$;
