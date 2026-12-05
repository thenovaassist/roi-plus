-- The assistant is now Roy (on brand with ROI). Renames the database names that carried the old name.
-- Deploy together with the app build that uses the new names. Safe to run twice.

do $$
begin
  if to_regclass('public.jarvis_insights') is not null and to_regclass('public.roy_insights') is null then
    alter table public.jarvis_insights rename to roy_insights;
  end if;
  if exists (select 1 from information_schema.columns
             where table_schema = 'public' and table_name = 'users' and column_name = 'jarvis_style') then
    alter table public.users rename column jarvis_style to roy_style;
  end if;
end $$;

-- Stored values that named the assistant
alter table public.activities drop constraint if exists activities_activity_type_check;
alter table public.activities drop constraint if exists activities_author_type_check;
update public.activities set activity_type = 'roy_alert' where activity_type = 'jarvis_alert';
update public.activities set author_type = 'roy' where author_type = 'jarvis';
alter table public.activities add constraint activities_activity_type_check check (activity_type in
  ('note', 'email', 'text', 'call', 'milestone_update', 'roy_alert', 'document_upload', 'status_change'));
alter table public.activities add constraint activities_author_type_check check (author_type in ('user', 'roy', 'system'));

alter table public.tasks drop constraint if exists tasks_source_check;
update public.tasks set source = 'roy' where source = 'jarvis';
alter table public.tasks add constraint tasks_source_check check (source in ('manual', 'roy', 'workflow'));

alter table public.emails drop constraint if exists emails_source_check;
update public.emails set source = 'roy_draft' where source = 'jarvis_draft';
alter table public.emails add constraint emails_source_check check (source in ('gmail', 'outlook', 'roy_draft'));

comment on table public.roy_insights is 'Roy''s insights for each agent (renamed from jarvis_insights).';
