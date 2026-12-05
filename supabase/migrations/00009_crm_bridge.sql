-- ============================================================
-- MIGRATION 00009 — CRM Bridge
-- Adds external sync columns, sync state tracking,
-- and capability flags on integrations.
-- ============================================================

-- ------------------------------------------------------------
-- Add external sync columns to contacts
-- ------------------------------------------------------------
alter table public.contacts
  add column external_synced_at timestamptz,
  add column external_updated_at timestamptz;

-- ------------------------------------------------------------
-- Add external sync columns to deals
-- ------------------------------------------------------------
alter table public.deals
  add column external_crm_id text,
  add column external_crm_source text,
  add column external_synced_at timestamptz,
  add column external_updated_at timestamptz;

create index idx_contacts_external on public.contacts(external_crm_source, external_crm_id);
create index idx_deals_external on public.deals(external_crm_source, external_crm_id);

-- ------------------------------------------------------------
-- Sync state tracking per integration + entity
-- ------------------------------------------------------------
create table public.crm_sync_state (
  id                  uuid primary key default uuid_generate_v4(),
  integration_id      uuid not null references public.integrations(id) on delete cascade,
  entity_type         text not null check (entity_type in ('contacts', 'deals')),
  last_cursor         text,
  cursor_type         text check (cursor_type in ('page_token', 'timestamp', 'id_offset')),
  last_full_sync_at   timestamptz,
  last_delta_sync_at  timestamptz,
  next_poll_at        timestamptz not null default now(),
  consecutive_errors  int not null default 0,
  unique(integration_id, entity_type)
);

create index idx_sync_state_due
  on public.crm_sync_state(next_poll_at)
  where consecutive_errors < 5;

-- ------------------------------------------------------------
-- Capabilities snapshot on integrations (for Roy prompt)
-- ------------------------------------------------------------
alter table public.integrations
  add column capabilities jsonb default '{}';

-- ------------------------------------------------------------
-- RLS — service role only for sync state
-- ------------------------------------------------------------
alter table public.crm_sync_state enable row level security;
-- No SELECT policy: only service role reads/writes.
