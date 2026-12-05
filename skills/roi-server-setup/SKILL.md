---
name: roi-server-setup
description: "Bring the ROI Workforce up on a server (Railway, Coolify or any Docker host) against Supabase, in shadow mode. Use when deploying ROI for the first time, moving it to a new server, or when `roi work` won't start."
---

# ROI server setup

Full runbook: `docs/DEPLOY.md`. Follow it in order; stop at the first FAIL from `roi doctor`.

## Steps
1. **Database.** Apply every file in `supabase/migrations` to the Supabase project (`supabase db push`). Confirm the
   team has a row in `public.organizations` with its `slug` set (Lightbourn: `lightbourn-group`).
2. **Variables.** On the server set `ROI_DATABASE_URL`, `ROI_VAULT_KEY`, `ANTHROPIC_API_KEY` and the keys the team has
   (`.env.example` lists them). The person types secret values themselves; never echo, print or commit one, and never
   put one inside a command you ask to have approved.
3. **Preflight.** `roi --tenant <slug> doctor`. FAIL lines block the start. WARN lines are fine for shadow mode; read
   each one out, because each names what stays off.
4. **Seed.** `roi --tenant <slug> versions seed` (prompts, skills and brains into prompt_versions).
5. **Start.** `roi work --workers 4` (the Docker image's default command). One container is enough for a pilot.
6. **First hour.** `roi census research`, `roi census run`, read the map with the person, then
   `roi census approve --campaign "<name>" --by "<their name>"` only when they say so.
7. **Verify.** `roi queue`, `roi outreach report`, `roi ledger`. In shadow mode every outbox row must say `shadow_sent`.

## Hard rules
- Never change `tenant.mode` or `courier.live_capabilities`. Going live needs a written instruction from Isaiah Aranda
  or Isacc Lightbourn, the broker's sign-off on file, and Twilio A2P registration approved.
- Never store or use an agent's MLS login. MLS data comes from the brokerage's licensed feed only.
- If a migration fails, stop and show the error. Don't edit old migrations; add a new one.
