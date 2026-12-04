-- Fix circular FK in handle_new_user trigger.
-- Problem: organizations.owner_id references users.id, but the trigger
-- tried to insert the organization BEFORE the user row existed.
-- Solution: insert user first (without org), then org, then update user with org_id.

create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer set search_path = ''
as $$
declare
  new_org_id uuid;
begin
  -- 1. Create the user profile first (without organization)
  insert into public.users (id, email, full_name, organization_id)
  values (
    new.id,
    new.email,
    coalesce(new.raw_user_meta_data->>'full_name', null),
    null  -- no org yet
  );

  -- 2. Now create the organization (owner_id FK to users will succeed)
  insert into public.organizations (name, owner_id, plan, seat_count)
  values (
    coalesce(new.raw_user_meta_data->>'full_name', new.email) || '''s Team',
    new.id,
    'pro',
    1
  )
  returning id into new_org_id;

  -- 3. Link the user to their organization
  update public.users
  set organization_id = new_org_id
  where id = new.id;

  return new;
end;
$$;
