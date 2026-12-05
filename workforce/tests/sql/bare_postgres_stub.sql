-- Minimal stand-in for the app schema so 00010 runs on a bare Postgres (tests, local Docker).
-- On Supabase, migrations 00001-00009 create the real public.organizations.
create table if not exists public.organizations (
  id uuid primary key default gen_random_uuid(),
  name text not null default ''
);
