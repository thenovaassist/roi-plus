-- The workforce system spec (docs/system): every model call logged, consent and suppression, compliance decisions,
-- versioned prompts and experiments, Census labels and the ROI Outreach List, the Orchestrator's day plan,
-- and sending-number health. The spec's team_id is this repo's organization_id (the team slug).

create table if not exists workforce.agent_calls (
  id               bigint generated always as identity primary key,
  organization_id  text not null references public.organizations(slug) on delete cascade on update cascade,
  created_at       timestamptz not null default now(),
  agent            text not null,
  task_type        text,
  prompt_version   text,
  skill_versions   jsonb,
  experiment_id    text,
  variant_id       text,
  model            text,
  tier             text,
  escalated        boolean not null default false,
  escalation_reason text,
  input_tokens     integer default 0,
  cached_tokens    integer default 0,
  output_tokens    integer default 0,
  cost_usd         numeric(10,5) default 0,
  latency_ms       integer,
  success          boolean,
  status           text,                      -- ok / failed / blocked_budget / blocked_runaway / blocked_agent_cap
  qa_score         numeric(3,2),
  lead_id          text,
  outcome          text,                      -- backfilled: reply / appointment / opt_out / complaint / none
  outcome_at       timestamptz
);
create index if not exists ix_wf_calls_org_agent on workforce.agent_calls(organization_id, agent, created_at);
create index if not exists ix_wf_calls_model on workforce.agent_calls(model, created_at);
create index if not exists ix_wf_calls_exp on workforce.agent_calls(experiment_id);

create table if not exists workforce.consent (
  id               bigint generated always as identity primary key,
  organization_id  text not null references public.organizations(slug) on delete cascade on update cascade,
  contact_id       text,
  phone_e164       text,
  scope            text not null check (scope in ('text_ok','email_only')),
  source           text not null,             -- form, portal, verbal-logged, broker-confirmed ...
  captured_at      timestamptz not null,
  evidence_url     text
);
create index if not exists ix_wf_consent on workforce.consent(organization_id, contact_id);
create index if not exists ix_wf_consent_phone on workforce.consent(organization_id, phone_e164);

-- Global on purpose: a number that opted out from one team is suppressed for every team. Never exposed to the app.
create table if not exists workforce.suppression (
  phone_e164       text primary key,
  reason           text not null,             -- opt_out / complaint / manual
  created_at       timestamptz not null default now(),
  source_org       text
);

create table if not exists workforce.compliance_decisions (
  id               text primary key,
  organization_id  text not null references public.organizations(slug) on delete cascade on update cascade,
  created_at       timestamptz not null default now(),
  contact_id       text,
  proposal_id      text,
  decision         text not null check (decision in ('PASS','BLOCK')),
  reasons          jsonb,
  fix_hint         text,
  draft            text
);
create index if not exists ix_wf_compliance on workforce.compliance_decisions(organization_id, created_at);

create table if not exists workforce.prompt_versions (
  id               text primary key,          -- 'sofia@v3', 'nepq-message-drafting@v5', 'nepq-lead-brain@v1'
  kind             text not null check (kind in ('agent','skill','brain')),
  name             text not null,
  body             text not null,
  status           text not null default 'draft' check (status in ('draft','experiment','active','retired')),
  protected        boolean not null default false,
  created_by       text not null,             -- 'chato' / 'coach' / 'system'
  created_at       timestamptz not null default now(),
  approved_by      text,
  approved_at      timestamptz
);
create unique index if not exists ux_wf_prompt_active on workforce.prompt_versions(name) where status = 'active';

-- Coach may never create or change a protected version (brains, compliance gate), and never activate anything directly.
create or replace function workforce.block_protected_coach_edits() returns trigger language plpgsql as $$
begin
  if new.created_by = 'coach' and (new.protected or new.name in (select name from workforce.prompt_versions where protected)) then
    raise exception 'Coach cannot create or modify protected versions';
  end if;
  if new.created_by = 'coach' and new.status = 'active' and new.approved_by is null then
    raise exception 'Coach cannot activate a version without an approval on record';
  end if;
  return new;
end $$;
drop trigger if exists trg_block_protected on workforce.prompt_versions;
create trigger trg_block_protected before insert or update on workforce.prompt_versions
  for each row execute function workforce.block_protected_coach_edits();

create table if not exists workforce.experiments (
  id               text primary key,
  organization_id  text,                      -- null = all teams
  created_at       timestamptz not null default now(),
  hypothesis       text not null,
  change_target    text not null,             -- prompt_versions.id or a config key
  control_version  text,
  test_version     text,
  traffic_pct      integer not null,
  min_sample       integer not null,
  primary_metric   text not null,
  guardrail_metrics jsonb not null,
  autonomy         text not null check (autonomy in ('auto','needs_chato')),
  status           text not null default 'proposed' check (status in ('proposed','running','promoted','rolled_back','stopped')),
  result           jsonb,
  decided_at       timestamptz
);

create table if not exists workforce.census_labels (
  organization_id  text not null references public.organizations(slug) on delete cascade on update cascade,
  run_id           text not null,
  crm_id           text not null,
  segment          text,
  intent           text,
  timeline         text,
  signals          jsonb,
  consent          text,
  contactable      boolean,
  confidence       numeric(3,2),
  owner            text,
  notes            text,
  labeled_by       text,                      -- rules / T3 / T2
  labeled_at       timestamptz,
  primary key (organization_id, run_id, crm_id)
);

create table if not exists workforce.outreach_list (
  organization_id  text not null references public.organizations(slug) on delete cascade on update cascade,
  run_id           text not null,
  rank             integer not null,
  crm_id           text not null,
  score            numeric(10,4),
  segment          text,
  reason           text,
  suggested_agent  text,
  created_at       timestamptz,
  primary key (organization_id, run_id, crm_id)
);
create index if not exists ix_wf_outreach_rank on workforce.outreach_list(organization_id, run_id, rank);

create table if not exists workforce.day_plans (
  organization_id  text not null references public.organizations(slug) on delete cascade on update cascade,
  plan_date        date not null,
  plan             jsonb,
  summary          text,
  reduced          boolean not null default false,
  created_at       timestamptz,
  primary key (organization_id, plan_date)
);

create table if not exists workforce.number_health (
  organization_id  text not null references public.organizations(slug) on delete cascade on update cascade,
  number           text not null,
  status           text not null default 'ok' check (status in ('ok','slowed','paused')),
  reason           text,
  until            timestamptz,
  updated_at       timestamptz,
  primary key (organization_id, number)
);

do $$
declare t text;
begin
  if exists (select 1 from pg_proc p join pg_namespace n on n.oid = p.pronamespace
             where n.nspname = 'workforce' and p.proname = 'my_org_slug') then
    foreach t in array array['agent_calls','consent','compliance_decisions','census_labels','outreach_list','day_plans','number_health']
    loop
      execute format('alter table workforce.%I enable row level security', t);
      execute format('grant select on workforce.%I to authenticated', t);
      execute format('drop policy if exists org_read on workforce.%I', t);
      execute format('create policy org_read on workforce.%I for select to authenticated using (organization_id = workforce.my_org_slug())', t);
    end loop;
    -- suppression, prompt_versions and experiments are internal: RLS on, no app access
    alter table workforce.suppression enable row level security;
    alter table workforce.prompt_versions enable row level security;
    alter table workforce.experiments enable row level security;
  end if;
end $$;
