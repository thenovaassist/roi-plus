# Runtime Architecture

Version 2.0. Where ROI runs, how Claude Code fits, and how costs stay low.

## The short version

- **Claude Code builds and maintains ROI.** It writes the code, tests it, and fixes it when you ask.
- **A small always-on service runs ROI.** A scheduler, a database and a webhook receiver keep the 17 agents working 24/7. It calls a Claude model only when a task needs judgment.
- **A Mac Mini is a good pilot server.** Plan the move to a cloud server before white-label.

## Why Claude Code shouldn't be the always-on loop

Claude Code is an interactive builder. Left running as the engine, it holds a long conversation open, spends tokens re-reading context, and has no built-in queue, retry or audit trail. Production work needs a deterministic body that wakes the right agent at the right time:

```
Webhooks (FUB, Meta, TikTok, Google) --> Receiver --> Postgres event log
                                                        |
                       Maestro scheduler (every 30 s + cron schedules)
                                                        |
        +---------------+---------------+---------------+
     plain code      small model      mid model       large model
  (Atlas sync,      (DM triage,     (Nova, Sofia,   (weekly review,
   Guardian,         opt-out         Scout, Prism,   hard conflicts)
   Courier, Baton,   intent)         briefs)
   Booker, Insight)
                                                        |
                         Guardian --> Outbox --> Courier --> providers
```

Claude Code's role: run `claude` in the repo to build features, run the golden tests, read the audit log when something looks wrong, and ship fixes. Low-frequency jobs (the weekly strategy review) can run headless with `claude -p` from cron. Any agent that needs Claude at runtime calls the API (or the Claude Agent SDK) with that agent's SKILL.md as its instructions.

## Hardware and hosting

| Phase | Host | Why |
|---|---|---|
| Pilot (now) | Mac Mini on a UPS, auto-restart after power loss, FileVault on | Cheap, private, fits the "small always-on server" plan for the existing FUB jobs |
| Webhooks | Cloudflare Tunnel (or similar) gives the Mac Mini a public HTTPS address without opening the network | FUB and Meta need a URL to call |
| Backups | Nightly encrypted Postgres backup to cloud storage, tested restore monthly | The database is the business |
| White-label | Cloud host with separate tenants | Uptime, isolation, other teams' data never on your hardware |

Build everything in Docker Compose (service, Postgres, receiver) from day one so moving to the cloud is a deploy, not a rewrite.

## Cost control (where the savings actually are)

1. **Plain code first.** Sync, rules, scheduling, rotation, slot math and reporting cost zero AI credits. That's most of the system.
2. **Right-size the model.** Small model for triage and yes/no classification, mid model for drafting and extraction, large model only for weekly reviews and hard conflicts (`config: model_routing`).
3. **Prompt caching.** The Conversation Brain, brand voice and agent skills are the same on every call. Caching them cuts repeat input cost sharply.
4. **Batch the nightly work.** Reactivation scoring and coverage reports run as batch jobs at lower cost.
5. **Only process changes.** Nova runs on new evidence, not on the whole database every day.
6. **Hard budget.** Maestro stops non-urgent model work at the daily cap ($15 default) and alerts at 80%. HOT lead handling (P0, P1) is exempt.

Verify current model pricing on the Anthropic pricing page before setting the budget; the cap is a config value.

## Reliability checklist

- Every job has an idempotency key; replaying an event never double-sends.
- Dead-letter queue reviewed within 4 business hours.
- Health check every minute; a missed check texts Isaiah.
- Kill switch reachable from a phone (global, per channel, per agent, per contact).
- Clock fixed in tests; replays are deterministic.
