-- ROI+ Foundation Schema
-- Core tables for users, organizations, contacts, deals, milestones,
-- stakeholders, activities, tasks, Jarvis insights, workflows, messages,
-- integrations, emails, and sync log.

-- ============================================================
-- EXTENSIONS
-- ============================================================
create extension if not exists "uuid-ossp";

-- ============================================================
-- ORGANIZATIONS
-- ============================================================
create table public.organizations (
  id uuid primary key default uuid_generate_v4(),
  name text not null,
  branding jsonb default '{}',
  owner_id uuid not null,
  plan text not null default 'pro',
  seat_count int not null default 1,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- ============================================================
-- USERS (extends Supabase auth.users)
-- ============================================================
create table public.users (
  id uuid primary key references auth.users(id) on delete cascade,
  email text not null,
  full_name text,
  phone text,
  avatar_url text,
  organization_id uuid references public.organizations(id),
  role text not null default 'agent' check (role in ('agent', 'team_lead', 'admin')),
  timezone text not null default 'America/Denver',
  preferences jsonb default '{}',
  subscription_tier text not null default 'pro' check (subscription_tier in ('pro', 'team', 'elite')),
  jarvis_style jsonb default '{}',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- Add FK from organizations.owner_id to users after users table exists
alter table public.organizations
  add constraint organizations_owner_id_fkey
  foreign key (owner_id) references public.users(id);

-- ============================================================
-- CONTACTS
-- ============================================================
create table public.contacts (
  id uuid primary key default uuid_generate_v4(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  first_name text not null,
  last_name text,
  email text,
  phone text,
  type text not null default 'lead' check (type in ('lead', 'client', 'past_client', 'sphere', 'vendor')),
  source text check (source in ('zillow', 'realtor', 'sphere', 'referral', 'fsbo', 'expired', 'manual', 'other')),
  lead_score int default 0 check (lead_score >= 0 and lead_score <= 100),
  stage text not null default 'new' check (stage in ('new', 'hot', 'warm', 'nurture', 'archive', 'client', 'past_client')),
  tags text[] default '{}',
  ai_summary text,
  last_contacted_at timestamptz,
  next_follow_up_at timestamptz,
  external_crm_id text,
  external_crm_source text,
  metadata jsonb default '{}',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index idx_contacts_org_stage on public.contacts(organization_id, stage);
create index idx_contacts_org_last_contacted on public.contacts(organization_id, last_contacted_at);
create index idx_contacts_lead_score on public.contacts(lead_score);

-- ============================================================
-- DEALS
-- ============================================================
create table public.deals (
  id uuid primary key default uuid_generate_v4(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  agent_id uuid not null references public.users(id),
  type text not null default 'buyer' check (type in ('buyer', 'seller', 'dual')),
  status text not null default 'active' check (status in ('active', 'pending', 'closed', 'fallen_through', 'archived')),
  property_address text not null,
  city text,
  state text,
  zip text,
  contract_price numeric(12, 2),
  earnest_money numeric(10, 2),
  option_fee numeric(10, 2),
  contract_date date,
  projected_close_date date,
  actual_close_date date,
  health_score int default 100 check (health_score >= 0 and health_score <= 100),
  client_contact_id uuid references public.contacts(id),
  client_portal_slug text unique,
  parsed_contract_data jsonb default '{}',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index idx_deals_org_status on public.deals(organization_id, status);
create index idx_deals_health on public.deals(health_score);
create index idx_deals_close_date on public.deals(projected_close_date);
create index idx_deals_portal_slug on public.deals(client_portal_slug);

-- ============================================================
-- DEAL MILESTONES
-- ============================================================
create table public.deal_milestones (
  id uuid primary key default uuid_generate_v4(),
  deal_id uuid not null references public.deals(id) on delete cascade,
  name text not null,
  label text not null,
  milestone_date date,
  completed_at timestamptz,
  status text not null default 'upcoming' check (status in ('upcoming', 'complete', 'overdue', 'at_risk')),
  calendar_synced boolean not null default false,
  calendar_event_id text,
  reminder_config jsonb default '{"3_days": true, "1_day": true, "morning_of": true}',
  notes text,
  is_custom boolean not null default false,
  sort_order int not null default 0,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index idx_milestones_deal on public.deal_milestones(deal_id, milestone_date, status);

-- ============================================================
-- DEAL STAKEHOLDERS
-- ============================================================
create table public.deal_stakeholders (
  id uuid primary key default uuid_generate_v4(),
  deal_id uuid not null references public.deals(id) on delete cascade,
  role text not null check (role in ('buyer', 'seller', 'buyer_agent', 'seller_agent', 'lender', 'title', 'inspector', 'appraiser', 'attorney', 'other')),
  name text not null,
  email text,
  phone text,
  company text,
  last_activity_at timestamptz,
  created_at timestamptz not null default now()
);

-- ============================================================
-- ACTIVITIES
-- ============================================================
create table public.activities (
  id uuid primary key default uuid_generate_v4(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  entity_type text not null check (entity_type in ('deal', 'contact')),
  entity_id uuid not null,
  activity_type text not null check (activity_type in ('note', 'email', 'text', 'call', 'milestone_update', 'jarvis_alert', 'document_upload', 'status_change')),
  content text,
  author_type text not null default 'user' check (author_type in ('user', 'jarvis', 'system')),
  author_id uuid,
  created_at timestamptz not null default now()
);

create index idx_activities_entity on public.activities(entity_type, entity_id, created_at desc);

-- ============================================================
-- TASKS
-- ============================================================
create table public.tasks (
  id uuid primary key default uuid_generate_v4(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  user_id uuid not null references public.users(id),
  title text not null,
  description text,
  source text not null default 'manual' check (source in ('manual', 'jarvis', 'workflow')),
  related_entity_type text,
  related_entity_id uuid,
  status text not null default 'pending' check (status in ('pending', 'completed', 'dismissed')),
  due_date date,
  completed_at timestamptz,
  created_at timestamptz not null default now()
);

create index idx_tasks_user_status on public.tasks(organization_id, user_id, status, due_date);

-- ============================================================
-- JARVIS INSIGHTS
-- ============================================================
create table public.jarvis_insights (
  id uuid primary key default uuid_generate_v4(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  user_id uuid not null references public.users(id),
  entity_type text,
  entity_id uuid,
  urgency text not null default 'info' check (urgency in ('critical', 'warning', 'info')),
  summary text not null,
  detail text,
  suggested_action jsonb,
  status text not null default 'active' check (status in ('active', 'dismissed', 'acted_on')),
  expires_at timestamptz,
  created_at timestamptz not null default now()
);

create index idx_insights_user_status on public.jarvis_insights(organization_id, user_id, status, urgency);

-- ============================================================
-- WORKFLOWS
-- ============================================================
create table public.workflows (
  id uuid primary key default uuid_generate_v4(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  created_by uuid not null references public.users(id),
  name text not null,
  description text,
  trigger_type text not null default 'manual' check (trigger_type in ('manual', 'scheduled', 'event')),
  schedule text, -- cron expression
  query_definition jsonb not null default '{}',
  action_type text not null default 'text' check (action_type in ('text', 'email', 'task', 'multi')),
  message_template text,
  auto_approve boolean not null default false,
  is_active boolean not null default true,
  last_run_at timestamptz,
  next_run_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- ============================================================
-- WORKFLOW RUNS
-- ============================================================
create table public.workflow_runs (
  id uuid primary key default uuid_generate_v4(),
  workflow_id uuid not null references public.workflows(id) on delete cascade,
  status text not null default 'pending_approval' check (status in ('pending_approval', 'approved', 'executing', 'completed', 'cancelled')),
  matched_contacts int not null default 0,
  messages_sent int not null default 0,
  errors int not null default 0,
  preview_data jsonb default '{}',
  approved_by uuid references public.users(id),
  approved_at timestamptz,
  completed_at timestamptz,
  created_at timestamptz not null default now()
);

-- ============================================================
-- MESSAGE QUEUE
-- ============================================================
create table public.message_queue (
  id uuid primary key default uuid_generate_v4(),
  workflow_run_id uuid references public.workflow_runs(id) on delete set null,
  contact_id uuid not null references public.contacts(id),
  channel text not null check (channel in ('text', 'email')),
  content text not null,
  subject text, -- for email
  status text not null default 'queued' check (status in ('queued', 'sent', 'delivered', 'failed', 'bounced')),
  scheduled_for timestamptz,
  sent_at timestamptz,
  error_detail text,
  created_at timestamptz not null default now()
);

create index idx_message_queue_status on public.message_queue(status, scheduled_for);

-- ============================================================
-- INTEGRATIONS
-- ============================================================
create table public.integrations (
  id uuid primary key default uuid_generate_v4(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  user_id uuid not null references public.users(id),
  provider text not null,
  type text not null check (type in ('email', 'crm', 'calendar', 'sms', 'data')),
  credentials jsonb default '{}', -- encrypted via Supabase Vault in production
  status text not null default 'disconnected' check (status in ('connected', 'error', 'disconnected', 'syncing')),
  last_sync_at timestamptz,
  sync_health text default 'healthy' check (sync_health in ('healthy', 'degraded', 'failed')),
  config jsonb default '{}',
  error_detail text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- ============================================================
-- SYNC LOG
-- ============================================================
create table public.sync_log (
  id uuid primary key default uuid_generate_v4(),
  integration_id uuid not null references public.integrations(id) on delete cascade,
  direction text not null check (direction in ('inbound', 'outbound')),
  entity_type text not null,
  records_processed int not null default 0,
  records_created int not null default 0,
  records_updated int not null default 0,
  errors int not null default 0,
  started_at timestamptz not null default now(),
  completed_at timestamptz,
  error_details jsonb
);

-- ============================================================
-- EMAILS
-- ============================================================
create table public.emails (
  id uuid primary key default uuid_generate_v4(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  user_id uuid not null references public.users(id),
  contact_id uuid references public.contacts(id),
  deal_id uuid references public.deals(id),
  direction text not null check (direction in ('inbound', 'outbound')),
  from_address text not null,
  to_address text not null,
  subject text,
  body_preview text,
  body_html text,
  thread_id text,
  status text not null default 'received' check (status in ('received', 'draft', 'pending_approval', 'sent', 'failed')),
  source text not null default 'gmail' check (source in ('gmail', 'outlook', 'jarvis_draft')),
  opened_at timestamptz,
  created_at timestamptz not null default now()
);

create index idx_emails_org_contact on public.emails(organization_id, contact_id);
create index idx_emails_thread on public.emails(thread_id);

-- ============================================================
-- ROW LEVEL SECURITY
-- ============================================================

-- Enable RLS on all tables
alter table public.organizations enable row level security;
alter table public.users enable row level security;
alter table public.contacts enable row level security;
alter table public.deals enable row level security;
alter table public.deal_milestones enable row level security;
alter table public.deal_stakeholders enable row level security;
alter table public.activities enable row level security;
alter table public.tasks enable row level security;
alter table public.jarvis_insights enable row level security;
alter table public.workflows enable row level security;
alter table public.workflow_runs enable row level security;
alter table public.message_queue enable row level security;
alter table public.integrations enable row level security;
alter table public.sync_log enable row level security;
alter table public.emails enable row level security;

-- Users: can read/write own row
create policy "users_own_row" on public.users
  for all using (auth.uid() = id);

-- Organizations: members can read their org
create policy "org_members_read" on public.organizations
  for select using (
    id in (select organization_id from public.users where id = auth.uid())
  );

-- Organizations: owner can update
create policy "org_owner_update" on public.organizations
  for update using (owner_id = auth.uid());

-- Organization-scoped tables: match user's organization_id
-- Helper function to get current user's org
create or replace function public.user_org_id()
returns uuid
language sql
stable
security definer
as $$
  select organization_id from public.users where id = auth.uid()
$$;

-- Contacts
create policy "contacts_org_isolation" on public.contacts
  for all using (organization_id = public.user_org_id());

-- Deals
create policy "deals_org_isolation" on public.deals
  for all using (organization_id = public.user_org_id());

-- Deal milestones: via deal's organization
create policy "milestones_via_deal" on public.deal_milestones
  for all using (
    deal_id in (select id from public.deals where organization_id = public.user_org_id())
  );

-- Deal stakeholders: via deal's organization
create policy "stakeholders_via_deal" on public.deal_stakeholders
  for all using (
    deal_id in (select id from public.deals where organization_id = public.user_org_id())
  );

-- Activities
create policy "activities_org_isolation" on public.activities
  for all using (organization_id = public.user_org_id());

-- Tasks
create policy "tasks_org_isolation" on public.tasks
  for all using (organization_id = public.user_org_id());

-- Jarvis insights
create policy "insights_org_isolation" on public.jarvis_insights
  for all using (organization_id = public.user_org_id());

-- Workflows
create policy "workflows_org_isolation" on public.workflows
  for all using (organization_id = public.user_org_id());

-- Workflow runs: via workflow's organization
create policy "runs_via_workflow" on public.workflow_runs
  for all using (
    workflow_id in (select id from public.workflows where organization_id = public.user_org_id())
  );

-- Message queue: via contact's organization
create policy "messages_via_contact" on public.message_queue
  for all using (
    contact_id in (select id from public.contacts where organization_id = public.user_org_id())
  );

-- Integrations
create policy "integrations_org_isolation" on public.integrations
  for all using (organization_id = public.user_org_id());

-- Sync log: via integration's organization
create policy "sync_log_via_integration" on public.sync_log
  for all using (
    integration_id in (select id from public.integrations where organization_id = public.user_org_id())
  );

-- Emails
create policy "emails_org_isolation" on public.emails
  for all using (organization_id = public.user_org_id());

-- ============================================================
-- AUTO-CREATE USER PROFILE ON SIGNUP
-- ============================================================
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer set search_path = ''
as $$
declare
  new_org_id uuid;
begin
  -- Create a personal organization for the new user
  insert into public.organizations (name, owner_id, plan, seat_count)
  values (
    coalesce(new.raw_user_meta_data->>'full_name', new.email) || '''s Team',
    new.id,
    'pro',
    1
  )
  returning id into new_org_id;

  -- Create the user profile
  insert into public.users (id, email, full_name, organization_id)
  values (
    new.id,
    new.email,
    coalesce(new.raw_user_meta_data->>'full_name', null),
    new_org_id
  );

  return new;
end;
$$;

-- Trigger on auth.users insert
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

-- ============================================================
-- UPDATED_AT TRIGGER
-- ============================================================
create or replace function public.update_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

create trigger set_updated_at before update on public.organizations for each row execute function public.update_updated_at();
create trigger set_updated_at before update on public.users for each row execute function public.update_updated_at();
create trigger set_updated_at before update on public.contacts for each row execute function public.update_updated_at();
create trigger set_updated_at before update on public.deals for each row execute function public.update_updated_at();
create trigger set_updated_at before update on public.deal_milestones for each row execute function public.update_updated_at();
create trigger set_updated_at before update on public.workflows for each row execute function public.update_updated_at();
create trigger set_updated_at before update on public.integrations for each row execute function public.update_updated_at();
