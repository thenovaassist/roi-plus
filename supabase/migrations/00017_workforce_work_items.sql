-- Work items: what the draft-only agents file for a person to review (content plans, ad briefs, call queues,
-- prospect queues, deal timelines, contract drafts, coaching sessions). Nothing here is an outside effect.

create table if not exists workforce.work_items (
  id               text primary key,
  organization_id  text not null references public.organizations(slug) on delete cascade on update cascade,
  agent            text not null,
  kind             text not null,
  subject          text,
  contact_id       text,
  status           text not null,
  payload          jsonb,
  reason_codes     jsonb,
  dedupe_key       text,
  owner            text,
  due_at           timestamptz,
  created_at       timestamptz not null default now(),
  reviewed_by      text,
  reviewed_at      timestamptz,
  review_note      text
);
create index if not exists ix_work_items on workforce.work_items(organization_id, agent, kind, status);

do $$
begin
  if exists (select 1 from pg_proc p join pg_namespace n on n.oid = p.pronamespace
             where n.nspname = 'workforce' and p.proname = 'my_org_slug') then
    alter table workforce.work_items enable row level security;
    grant select on workforce.work_items to authenticated;
    drop policy if exists org_read on workforce.work_items;
    create policy org_read on workforce.work_items for select to authenticated
      using (organization_id = workforce.my_org_slug());
  end if;
end $$;
