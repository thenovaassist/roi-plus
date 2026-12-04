# ROI

The AI operations team for real estate teams: an app agents use every day, and an always-on workforce of AI agents that works the pipeline behind it, with every outside action checked by one safety layer.

| Part | Folder | Runs on |
|---|---|---|
| Web app: Jarvis assistant, deals, contracts, training, prospects | `apps/web` | Vercel |
| Workforce: Maestro, Guardian, Courier + the agent roster | `workforce` | Railway or Coolify (Docker) |
| One database: app tables + `workforce` schema, RLS per team | `supabase` | Supabase |

## Status: Phase 1 (Consolidate)

- [x] One repo: roi-plus app, v0.2 Workforce, docs, skills, legacy FUB agent
- [x] Workforce runs on Postgres (`supabase/migrations/00010_workforce.sql`), with team-scoped RLS (`00011`)
- [x] `tenant_id` renamed to `organization_id`; `seen` and `switches` are now scoped per team (v0.2 leak fixed)
- [x] Worker pool: `roi work --workers N`, SKIP LOCKED claims, one contact per worker at a time, one scheduler leader, crashed-worker recovery
- [x] AI budget enforced per team, every model call priced and logged to `workforce.usage`
- [x] Tests pass on SQLite and Postgres
- [x] Baton live-ready: Twilio agent alerts; CRM claims and calls stop rotation
- [x] Approved AI disclosure wording enforced by Guardian; consent never assumed
- [x] CRM adapter layer (Follow Up Boss first) so the same Workforce serves BoldTrail and Lofty teams
- [x] Sofia outreach campaigns with run and daily summaries
- [x] Census: maps the CRM before any outreach, ranks opportunities, proposes campaigns for approval
- [ ] Next: BoldTrail and Lofty adapters, National DNC check, live floor on Supabase, Jarvis actions as proposals

See `CLAUDE.md` for rules and commands, `docs/workforce/00_MASTER.md` for the agent org chart.
