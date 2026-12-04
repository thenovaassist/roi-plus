-- ============================================================
-- MIGRATION 00010 — ROI Workforce engine tables
-- The v0.2 Workforce (Python) moves from SQLite into Postgres.
-- Everything lives in its own schema, `workforce`, so it can't
-- collide with the app's public.contacts / public.message_queue.
-- Phase 2 links workforce.contacts to public.contacts (crm_contact_id).
--
-- Tenancy: every row carries organization_id = the team's slug
-- (public.organizations.slug). A slug, not the uuid, because policy
-- files, vault folders and the CLI are all keyed by it.
--
-- RLS policies that need Supabase auth live in 00011 so this file
-- also runs on a bare Postgres (tests, local Docker).
-- ============================================================

create schema if not exists workforce;

-- Team slug on the app's organizations table.
alter table public.organizations add column if not exists slug text unique;

-- ------------------------------------------------------------
-- Contacts as the Workforce sees them (one row per person per team)
-- ------------------------------------------------------------
create table if not exists workforce.contacts (
  id                      text primary key,
  organization_id         text not null references public.organizations(slug) on delete cascade on update cascade,
  crm_contact_id          uuid,                 -- public.contacts.id, linked in phase 2
  crm_id                  text,
  first_name              text,
  last_name               text,
  phone                   text,
  email                   text,
  owner                   text,
  source                  text,
  stage                   text,
  inquiry_type            text,
  language                text default 'en',
  temperature             text,
  temp_reasons            text,
  consent_sms             integer default 0,   -- no automated texts until consent is recorded
  suppressed              integer default 0,
  paused_until            timestamptz,
  last_human_activity_at  timestamptz,
  last_inbound_at         timestamptz,
  last_touch_at           timestamptz,
  cadence_step            integer default 0,
  next_cadence_at         timestamptz,
  next_check_at           timestamptz,
  unanswered              integer default 0,
  created_at              timestamptz,
  updated_at              timestamptz
);
create unique index if not exists ux_wf_contacts_crm on workforce.contacts(organization_id, crm_id);
create index if not exists ix_wf_contacts_cadence on workforce.contacts(organization_id, temperature, next_cadence_at) where suppressed = 0;
create index if not exists ix_wf_contacts_check on workforce.contacts(organization_id, next_check_at) where suppressed = 0;
create index if not exists ix_wf_contacts_phone on workforce.contacts(organization_id, phone);

create table if not exists workforce.messages (
  id               bigint generated always as identity primary key,
  organization_id  text not null references public.organizations(slug) on delete cascade on update cascade,
  contact_id       text references workforce.contacts(id) on delete cascade,
  direction        text,
  channel          text,
  author           text,
  body             text,
  at               timestamptz
);
create index if not exists ix_wf_messages_contact on workforce.messages(organization_id, contact_id, id);

create table if not exists workforce.facts (
  id               bigint generated always as identity primary key,
  organization_id  text not null references public.organizations(slug) on delete cascade on update cascade,
  contact_id       text references workforce.contacts(id) on delete cascade,
  key              text,
  value            text,
  label            text,
  source           text,
  as_of            timestamptz
);
create index if not exists ix_wf_facts_contact on workforce.facts(organization_id, contact_id, id);

-- ------------------------------------------------------------
-- Event queue. Workers claim with FOR UPDATE SKIP LOCKED.
-- status: pending -> running -> done | dead_letter
-- ------------------------------------------------------------
create table if not exists workforce.events (
  id               bigint generated always as identity primary key,
  organization_id  text not null references public.organizations(slug) on delete cascade on update cascade,
  type             text not null,
  contact_id       text,
  payload          jsonb,
  priority         integer default 5,
  status           text not null default 'pending' check (status in ('pending','running','done','dead_letter','cancelled')),
  trace_id         text,
  run_after        timestamptz,
  locked_by        text,
  locked_at        timestamptz,
  attempts         integer not null default 0,
  created_at       timestamptz,
  done_at          timestamptz,
  error            text
);
create index if not exists ix_wf_events_claim on workforce.events(priority, id) where status = 'pending';
create index if not exists ix_wf_events_running on workforce.events(locked_at) where status = 'running';
create index if not exists ix_wf_events_contact on workforce.events(organization_id, contact_id);

-- ------------------------------------------------------------
-- Control plane: proposal -> Guardian -> outbox -> Courier
-- ------------------------------------------------------------
create table if not exists workforce.proposals (
  id               text primary key,
  organization_id  text not null references public.organizations(slug) on delete cascade on update cascade,
  trace_id         text,
  contact_id       text,
  agent            text,
  capability       text,
  payload          jsonb,
  payload_hash     text,
  status           text,
  decision         text,
  reason_codes     jsonb,
  created_at       timestamptz,
  decided_at       timestamptz
);
create index if not exists ix_wf_proposals_review on workforce.proposals(organization_id, status);

create table if not exists workforce.outbox (
  id               text primary key,
  organization_id  text not null references public.organizations(slug) on delete cascade on update cascade,
  proposal_id      text unique references workforce.proposals(id),
  capability       text,
  contact_id       text,
  status           text,
  provider_ref     text,
  attempt          integer default 0,
  at               timestamptz,
  detail           jsonb
);
create index if not exists ix_wf_outbox_status on workforce.outbox(organization_id, status);

create table if not exists workforce.handoffs (
  id               text primary key,
  organization_id  text not null references public.organizations(slug) on delete cascade on update cascade,
  contact_id       text,
  trace_id         text,
  reason           text,
  protected_owner  text,
  state            text,
  owner            text,
  created_at       timestamptz,
  started_at       timestamptz,
  accepted_at      timestamptz,
  first_call_at    timestamptz,
  disposition      text,
  step             text,
  offered          jsonb,
  excluded         jsonb,
  rotation_log     jsonb,
  plan             jsonb
);
create index if not exists ix_wf_handoffs_open on workforce.handoffs(organization_id, state);
create index if not exists ix_wf_handoffs_contact on workforce.handoffs(organization_id, contact_id);

create table if not exists workforce.offers (
  id               bigint generated always as identity primary key,
  organization_id  text not null references public.organizations(slug) on delete cascade on update cascade,
  agent_id         text,
  handoff_id       text,
  at               timestamptz,
  kind             text
);
create index if not exists ix_wf_offers_agent on workforce.offers(organization_id, agent_id, at);

-- Dedupe of provider records. v0.2 had no tenant column here (cross-team leak); fixed.
create table if not exists workforce.seen (
  organization_id  text not null references public.organizations(slug) on delete cascade on update cascade,
  provider         text not null,
  ref              text not null,
  contact_id       text,
  at               timestamptz,
  primary key (organization_id, provider, ref)
);

-- Kill switches. v0.2 had no tenant column here (one team's switch hit everyone); fixed.
-- organization_id '*' = platform-wide switch, checked for every team.
create table if not exists workforce.switches (
  organization_id  text not null,
  level            text not null,
  key              text not null,
  active           integer,
  at               timestamptz,
  primary key (organization_id, level, key)
);

create table if not exists workforce.audit (
  id               bigint generated always as identity primary key,
  organization_id  text not null references public.organizations(slug) on delete cascade on update cascade,
  at               timestamptz,
  actor            text,
  action           text,
  contact_id       text,
  trace_id         text,
  detail           jsonb
);
create index if not exists ix_wf_audit_contact on workforce.audit(organization_id, contact_id, id);
create index if not exists ix_wf_audit_action on workforce.audit(organization_id, action);

-- ------------------------------------------------------------
-- Sofia outreach runs: what each campaign pass did, for the summary and the daily report.
-- ------------------------------------------------------------
create table if not exists workforce.outreach_runs (
  id               text primary key,
  organization_id  text not null references public.organizations(slug) on delete cascade on update cascade,
  campaign         text,
  started_at       timestamptz,
  finished_at      timestamptz,
  mode             text,
  counts           jsonb,
  summary          text
);
create index if not exists ix_wf_outreach_runs on workforce.outreach_runs(organization_id, started_at);

-- ------------------------------------------------------------
-- Census: the CRM map every agent works from (segments, labels, opportunities, proposed campaigns).
-- ------------------------------------------------------------
create table if not exists workforce.crm_map (
  id               text primary key,
  organization_id  text not null references public.organizations(slug) on delete cascade on update cascade,
  generated_at     timestamptz,
  data             jsonb,
  summary          text
);
create index if not exists ix_wf_crm_map on workforce.crm_map(organization_id, generated_at);

-- ------------------------------------------------------------
-- Model usage: one row per model call. Budget checks and billing read this.
-- ------------------------------------------------------------
create table if not exists workforce.usage (
  id                     bigint generated always as identity primary key,
  organization_id        text not null references public.organizations(slug) on delete cascade on update cascade,
  at                     timestamptz not null,
  day                    date not null,
  agent                  text,
  tier                   text,
  model                  text,
  input_tokens           integer default 0,
  output_tokens          integer default 0,
  cache_read_tokens      integer default 0,
  cache_write_tokens     integer default 0,
  cost_usd               numeric(12,6) default 0,
  urgent                 integer default 0,
  status                 text            -- ok | blocked_budget | failed
);
create index if not exists ix_wf_usage_day on workforce.usage(organization_id, day);
