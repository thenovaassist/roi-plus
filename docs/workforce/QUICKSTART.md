# ROI v0.1 Quickstart (test run)

Everything runs in **shadow mode**. ROI reads, thinks and records what it *would* do. Nothing is sent to clients or agents, and nothing is written to Follow Up Boss.

## 1. Install (Mac Mini or laptop, Python 3.11+)

```bash
cd roi-workforce
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,keychain]"
roi --help
```

`keychain` lets Vault store its master key in macOS Keychain. Without it, Vault uses `~/.roi/keys/<team>.key` (permissions 0600).

## 2. Watch the pipeline think (no accounts needed)

```bash
roi simulate                      # all 7 scenarios
roi simulate hot_instagram        # Spanish IG lead -> Baton rotation -> agent accepts -> first call
roi simulate nobody_answers       # rotation -> broadcast -> escalation -> incident -> critical page
roi simulate warm_to_appointment  # Sofia cadence -> client says yes -> Booker offers 2 real slots
```

Other scenarios: `protected_owner`, `after_hours`, `opt_out`, `prompt_injection`. Each run uses a throwaway database and a fixed clock.

Run the tests: `pytest -q`

## 2b. Watch the live floor

```bash
roi dashboard --demo              # http://localhost:8787 : nonstop synthetic leads, agents working live
roi dashboard --demo --speed 10   # faster (simulated minutes per real second)
roi dashboard                     # live view of your real shadow runs (keep `roi run` going in another window)
roi dashboard --record day.html   # save one simulated day as a replay page
```

The map shows each agent's action count, with a token travelling the real route on every handoff (gold = allowed, red = held by Guardian). Below it: the live log, key figures, a strip for every lead moving through the stages, and a ledger of each agent's last action. It binds to localhost only.

## 3. Let Roy set up the team

The Lightbourn settings are already drafted in `tenants/lightbourn-group/`. Review them, fix the roster (who speaks Spanish, who is in lead rotation, each agent's `fub_user_id`), then approve:

```bash
roi roy approve --by "Isaiah Aranda"
```

To set up a new team interactively: `roi --tenant new-team roy start`
Or from a file: `roi roy start --answers examples/roy_answers_lightbourn.yaml`

## 4. Connect Follow Up Boss (read-only)

Use the API key from a dedicated "ROI System" FUB user if you have one; otherwise the existing admin key.

```bash
roi vault set FUB_API_KEY         # hidden prompt, stored encrypted
roi fub whoami                    # confirms the key works
roi fub pull --limit 25           # reads 25 recent people into ROI's local database
roi run --once                    # Nova scores them, Baton/Sofia decide, everything shadow-recorded
roi report                        # Insight summary
roi trace <contact_id>            # everything ROI did for one person
roi queue                         # drafts waiting for human review
```

The first `fub pull` prints your FUB users with their IDs. Copy each ID into `roster.yaml` as `fub_user_id` so ROI knows who owns each lead.

## 4b. Texting clients through FUB (screen-sender)

Sofia's texts go out through Follow Up Boss's own texting screen, from a dedicated FUB user, on your FUB number, and land on the lead's timeline. Courier's screen-sender is a fixed script: it types the exact Guardian-approved text, presses send, and confirms the text shows on the timeline. If the page looks different, it stops and reports; it never improvises.

```bash
pip install -e ".[browser]" && playwright install chromium
roi fubui login                                   # log in once as the dedicated user (2FA included)
roi fubui inspect --person <FUB_ID>               # screenshot of a lead page to confirm the buttons
roi fubui test --person <FUB_ID> --text "Test"    # works only if that person's number is on the safe list
```

Then, in `tenants/lightbourn-group/policy.yaml`:
- `fub_ui.safe_list`: your own phone numbers for testing (E.164, e.g. +19155550123)
- `fub_ui.selectors`: adjust if `inspect` shows different button names
- `tenant.mode: limited_live` and `courier.live_capabilities: [client_message]` to let `roi run` send to the safe list
- Nobody outside the safe list can be texted until `tenant.mode: live`, which also requires the broker's AI disclosure decision

Pace: 45 seconds between texts, 40 an hour, 200 a day (`fub_ui` in the policy). Client replies are read back from FUB's text history through the API every loop, and opt-outs stop any text still in the queue.

Before turning it on for clients: ask FUB in writing whether a dedicated user running automated texting through the web app is allowed, and confirm texting consent with your broker.

## 5. Optional: use Claude for Nova and Sofia

```bash
roi vault set ANTHROPIC_API_KEY
roi simulate --llm hot_instagram
```

Without a key, everything runs on deterministic rules and vetted templates. Every model draft still has to pass Guardian's content rules or falls back to a template. Model IDs live in `config/policy.defaults.yaml` (`model_routing.models`); confirm them before relying on them.

## Safety controls

```bash
roi kill on                       # global kill switch
roi kill on --level contact --key <contact_id>
roi kill off
```

## What v0.1 does and doesn't do

| Works now | Not yet |
|---|---|
| Atlas FUB read (people), contact records, dedupe by FUB id and phone | FUB webhooks (polling only), notes/texts/calls history import |
| Nova facts, temperature, handoff flags, Spanish detection | Freshness review queue UI |
| Baton full rotation, fair share, Spanish-first, escalation, incident, reopen if no call | Real agent alerts (SMS/voice provider) |
| Sofia templates (EN/ES) + optional Claude drafts, one question, Guardian checks | Client texting live for real clients (screen-sender built, safe list only) |
| Guardian hard denies, contact hours, caps, takeover, kill switch, content rules | Broker-approved live gates |
| Courier shadow receipts; FUB screen-sender for texts; FUB note/task/assign writes coded but off | Turning on `courier.live_capabilities` for clients |
| Booker 2 verified slots from a calendar file | Google Calendar adapter |
| Pulse cadence and decay, Scout from a listings file | MLS / FlexMLS adapter |
| Insight report, Roy setup, Vault, live floor dashboard | Compass, Roster, social desks |

SQLite is used for the test run. The schema maps directly to Postgres for the always-on server.
