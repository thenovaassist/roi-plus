# Harness audit: is this repo ready to run on a server with Claude Code?

Audited December 4, 2026, on branch `merge/phase-1-consolidate`. "Harness" here means everything around the agents:
instructions, skills, brains, config, guardrails, tests, deploy and operations.

## Verified end to end
A clean install (`pip install ./workforce`) against a fresh Postgres with migrations 00010 to 00016, then
`roi versions seed`, `roi doctor` and `roi work`: the pool started, planned the day (reduced plan, because Census had
no CRM key), ran Coach, Monitor and the morning report, and every outside action was `shadow_sent`.
Tests: 157 on SQLite, 162 on Postgres. A Docker build could not be run in the build sandbox; build it once on the server.

## Found and fixed in this audit
| # | Problem | Why it mattered | Fix |
|---|---|---|---|
| 1 | The Vault's access list didn't include the new keys | Courier couldn't read the SendGrid or Lofty key and Scout couldn't read the MLS token, so CMA emails, Lofty sends and the MLS sync would fail the moment they went live | Added the keys for courier, scout, census, atlas |
| 2 | Local Docker setup applied only migration 00010 | Workers would crash on the first tick: no crm_profile, cma_reports, agent_calls and the rest | `docker-compose.yml` applies 00010, 00012, 00013, 00014, 00016 |
| 3 | The worker image didn't include `skills/` or the agent prompts | `roi versions seed` would seed almost nothing on the server | Dockerfile copies `skills/` and `docs/system/` |
| 4 | Sofia drafted from the conversation brain only | The NEPQ Lead Brain's hard rules (fair housing, no advice, no invented facts, AI honesty) were a doc, not part of her prompt | Both brains go into every draft; the Lead Brain moved to `config/brain/` so it ships in the image |
| 5 | No `.claude/` folder | Claude Code on the server wouldn't see any of the repo's skills, and had no permission rules | `.claude/skills` points at `skills/`; `.claude/settings.json` allows read-only checks and denies reading `.env` and Vault files |
| 6 | No preflight | No way to know what's missing before starting, or why something is off | `roi doctor` |
| 7 | No env template, deploy runbook or Railway config | Tomorrow's setup would be guesswork | `.env.example`, `docs/DEPLOY.md`, `railway.json` |
| 8 | No CI | Nothing ran the tests on a push | `.github/workflows/workforce-tests.yml` (SQLite and Postgres) |
| 9 | `roi doctor` printed a stack trace on a bad database URL | The most likely first-day error was the least readable | One clear FAIL line |

## Skills (Claude Code loads them from `.claude/skills`)
- Per agent: `roi-atlas`, `roi-baton`, `roi-booker`, `roi-courier`, `roi-guardian`, `roi-insight`, `roi-maestro`,
  `roi-nova`, `roi-pulse`, `roi-roy`, `roi-scout`, `roi-sofia`, `roi-vault`, the social desks, `roi-shared-contract`
- Procedures from the system spec: `compliance-gate`, `crm-census-analysis`, `crm-send-router`,
  `nepq-message-drafting`, `ops-report`
- New for operating the server: `roi-server-setup`, `roi-daily-ops`, `roi-add-crm`

## Brains
- `config/brain/conversation_brain.md`: NEPQ mindset, pattern interrupt, tonality, the 3 C's
- `config/brain/nepq-lead-brain.md`: shared doctrine and hard rules for every lead-facing agent
Both are versioned in prompt_versions, protected, and changed by Chato only.

## Still open (not fixed here)
| Gap | Risk | Next step |
|---|---|---|
| Vault file lives on the container's disk | Keys stored with `roi vault set` vanish on a redeploy without a volume | One team: use server variables. More teams: mount a volume at `/app/tenants`, or move the Vault to Supabase Vault |
| No uptime alert | If the worker dies overnight nobody is told | Add an uptime check on the service plus a heartbeat row the check can read |
| Atlas polls FUB for replies | Spends rate limit; replies lag by the tick interval | Register ROI as a FUB system for webhooks |
| Outcomes aren't backfilled onto agent_calls | Monitor's reply and appointment rates per tier are thin until they are | Backfill from CRM events |
| The spec's Phase 1 expired-listing pilot (CSV intake, playbooks) | Not built; the Command Center page is a mock-up | Next build |
| Roy's app actions still write directly | They should go proposal -> Guardian like the workforce | Route Roy's write actions through proposals |
| The app's integrations page stores keys unencrypted | Don't add MLS or SendGrid keys there | Move to Supabase Vault first |
| Old ElevenLabs key in the public repo's history | Anyone can read it | Rotate it (flagged earlier) |
| BoldTrail adapter, Google Calendar, national DNC check | Planned, not built | In order of the first team that needs them |
