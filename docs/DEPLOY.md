# Deploying the ROI Workforce (shadow mode)

One worker container, the Supabase database, and a handful of variables. Nothing reaches a client in shadow mode:
every action is decided by Guardian and recorded by Courier as `shadow_sent`.

Claude Code on the server: open this repo and say "set up the ROI server". The `roi-server-setup` skill walks these
same steps. Run `roi doctor` any time to see what's blocking.

## 1. Database (Supabase)
1. Apply every migration in `supabase/migrations` in order (`supabase db push`). 00015 renames the old Jarvis names
   to Roy, so deploy the web app from this branch at the same time.
2. Make sure the team's row in `public.organizations` has its slug: `lightbourn-group`.
3. For Roy's MLS search and CMAs in the app: Supabase > Settings > API > Exposed schemas, add `workforce`.
4. Past about 10 workers, use Supabase's connection pooler string for `ROI_DATABASE_URL`.

## 2. Variables on the server
See `.env.example`. Required: `ROI_DATABASE_URL`, `ROI_VAULT_KEY`. Then `ANTHROPIC_API_KEY` and `FUB_API_KEY`
(the "ROI Assistant" user, Broker or Admin role). Twilio, SendGrid and the MLS token can come later.

The Vault reads a key from the server's variables when it isn't stored in the Vault file. For one team, variables
are the simplest. For several teams, each team's keys must go in its own Vault (`roi --tenant <slug> vault set NAME`)
and `/app/tenants` needs a persistent volume, because a variable is shared by every team on that server.

## 3. Start
- **Railway:** new service from this repo. `railway.json` points at `workforce/Dockerfile` and runs `roi work`.
- **Coolify or any Docker host:** `docker build -f workforce/Dockerfile -t roi-workforce . && docker run -d --restart always --env-file .env roi-workforce`
- **Plain server with Claude Code:** `pip install ./workforce`, set `ROI_HOME=$PWD/tenants ROI_CONFIG_DIR=$PWD/config`,
  then `roi work --workers 4` under systemd, tmux or similar so it survives a logout.

Then, once: `roi --tenant lightbourn-group versions seed` and `roi --tenant lightbourn-group doctor`.

## 4. First day
```
roi --tenant lightbourn-group census research     # what the FUB key can do, every agent's route
roi --tenant lightbourn-group census run          # the CRM map
roi --tenant lightbourn-group census approve --campaign "<name>" --by "Isaiah Aranda"
roi --tenant lightbourn-group census labels       # label contacts, build the ROI Outreach List
roi --tenant lightbourn-group plan                # today's plan
```
After that the server runs the day on its own: Coach 5:00, Monitor 5:15, labels 6:30, plan and morning report 7:00,
texting window 8 to 8, outreach summary 6:00 PM, Ledger 9:00 PM.

## 5. What stays off until a person turns it on
| To turn on | Needs |
|---|---|
| Agent alerts by text (Baton) | Twilio keys and numbers, agents' phones in the roster, `courier.live_capabilities: [agent_alert]`, mode `limited_live` |
| Client texts (Sofia) | Broker's signed AI disclosure and name in policy, A2P 10DLC approved, a send route chosen, written go-ahead from Isaiah or Isacc |
| MLS search, Scout, CMAs | GEPAR feed approved, `roi roy mls`, token in the Vault |
| CMA emails | SendGrid key, `courier.email.from` on a verified domain |
| Coach promoting winners on its own | `oversight.coach.auto_promote: true`, after a few weeks of its calls being right |

## 6. If something looks wrong
`roi --tenant <slug> kill on` stops every outside action for the team. Then `roi trace <contact_id>` and `roi queue`.
