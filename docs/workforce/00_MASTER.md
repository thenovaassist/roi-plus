# ROI AI Workforce Operating System

Version 2.1 - Lightbourn Group El Paso pilot, built to become a white-label platform
System owner: Isaiah Aranda (admin and builder). Team lead: Isacc Lightbourn.
Default launch mode: shadow, read-only, draft-only, human-reviewed
Every number referenced in this package lives in `config/policy.defaults.yaml`.

## North star

More **attended qualified appointments and closed transactions**, with no client left waiting and no agent left guessing. ROI runs like a company: departments, a chief of each department, written handoff rules, measurable deadlines, and a paper trail for every action.

## Command principle

**Maestro assigns. Guardian authorizes. Courier executes.** No other agent can approve its own action or touch an outside system. Licensed humans own advice, negotiation and the relationship.

## Org chart (17 agents, 6 departments)

| # | Agent | Title | Department | Former name |
|---|---|---|---|---|
| 01 | **Maestro** | Chief Operating Officer | Executive Command | Orchestrator |
| 02 | **Guardian** | Policy, Consent and Safety Authority | Control and Compliance | Guardian |
| 03 | **Courier** | Authorized Execution and Reconciliation | Control and Compliance | Dispatcher |
| 04 | **Atlas** | CRM Intelligence and Identity | Data Intelligence | Atlas |
| 05 | **Nova** | Intent and Criteria Intelligence | Data Intelligence | Nova |
| 06 | **Sofia** | Client Conversation Lead (Connect, Convert, Close) | Sales and Conversion | Echo |
| 07 | **Scout** | Listing Match and Market Assistant | Sales and Conversion | Scout |
| 08 | **Pulse** | Long-Term Nurture and Timing | Sales and Conversion | Pulse |
| 09 | **Booker** | Appointment and Showing Coordinator | Sales and Conversion | Closer |
| 10 | **Baton** | Human Handoff and Agent Rotation | Sales and Conversion | Human_Handoff |
| 11 | **Prism** | Chief Social Officer | Social Media | Muse |
| 12 | **Radar** | Social Traffic Auditor | Social Media | new |
| 13 | **Lens** | Instagram Desk | Social Media | new |
| 14 | **Loop** | TikTok Desk | Social Media | new |
| 15 | **Commons** | Facebook Desk | Social Media | new |
| 16 | **Studio** | YouTube Desk | Social Media | new |
| 17 | **Insight** | Analytics, Accountability and Pace Setter | Analytics and Accountability | Insight |

### Why these names changed

- **Echo is now Sofia.** She's the only agent whose work reaches clients, so she gets a human name. Whether clients see "Sofia" or the agent's name, and how AI use is disclosed, is a broker/attorney decision (`consent.ai_disclosure`). Live mode is blocked until it is set.
- **Muse is now Prism.** Meta's own AI agent is called Muse, and Isacc already uses it to answer Instagram and Facebook leads. Using the same name for our social chief would confuse agents and future white-label buyers. **Meta Muse is treated as an outside contractor** (an external tool our social desks monitor and audit), not one of our agents. Prism splits one brand into every platform, the way a prism splits light.
- **Closer is now Booker.** "Close" is Sofia's third step. Keeping "Closer" for the scheduling agent mixed up two different jobs.
- **Human_Handoff is now Baton.** A handoff is a baton pass, and Baton runs the agent rotation.
- **Orchestrator is now Maestro, Dispatcher is now Courier.** Names, not job descriptions.
- **Voice reference fixed.** Sofia writes in The Lightbourn Group brand voice (brand-voice skill), not a personal name.

## ROI HQ (the layer above every team's workforce)

| # | Agent | Title | Status |
|---|---|---|---|
| HQ1 | **Roy** | The Architect: every new team's first conversation. Learns the team and market, writes that team's settings (never its code) for human approval | Built (v0.1, `src/roi/roy.py`) |
| HQ2 | **Vault** | Credential Custodian: encrypted keys per team, least access per agent, access log without values. The team always owns and can export its data | Built (v0.1, `src/roi/vault.py`) |
| next | Census | Team import: roster and each agent's stats | Deferred |
| next | Surveyor | Market research: prices, days on market, inventory, local contact rules | Deferred (Roy takes market inputs manually) |

**One codebase, many teams.** Roy tailors settings. Code ships as versions to every team at once.

### Deferred (pipeline first)

Roster (best-qualified, most-available agent for each handoff), Compass (daily coaching check-ins, with Shilo for call grading), Census, Surveyor, Magnet (recruiting), Anchor (transaction ops, with Ariel), Easel (listing ops, with Aileen), Keepsake (past clients). Sisu is the planned source for goals and production once a connection exists.

## Workforce map

```mermaid
flowchart TD
    subgraph EXEC[Executive Command]
      MA[01 Maestro - COO]
    end
    subgraph SOC[Social Media Department]
      PR[11 Prism - Chief Social Officer]
      RA[12 Radar - Social Auditor]
      LE[13 Lens - Instagram]
      LO[14 Loop - TikTok]
      CO[15 Commons - Facebook]
      ST[16 Studio - YouTube]
      MM((Meta Muse - external tool))
    end
    subgraph DATA[Data Intelligence]
      AT[04 Atlas - CRM identity]
      NO[05 Nova - intent and criteria]
    end
    subgraph SALES[Sales and Conversion]
      SO[06 Sofia - Connect Convert Close]
      SC[07 Scout - listings]
      PU[08 Pulse - nurture]
      BO[09 Booker - appointments]
      BA[10 Baton - human handoff]
    end
    subgraph CTRL[Control and Compliance]
      GU[02 Guardian - allow deny review]
      CU[03 Courier - execute and reconcile]
    end
    subgraph MEAS[Analytics]
      IN[17 Insight - reports and Pace Setter]
    end
    HUM[Licensed agents, Isacc, Isaiah]

    PR --> LE & LO & CO & ST
    MM -. replies in IG and FB DMs .-> LE & CO
    LE & LO & CO & ST --> RA
    LE & LO & CO & ST -->|captured lead| AT
    AT --> NO
    NO -->|HOT| BA
    NO -->|HOT ack, WARM| SO
    NO -->|NURTURE| PU
    NO -->|criteria| SC
    SC --> SO
    PU -->|due check-in| SO
    SO -->|reply facts| NO
    SO -->|appointment intent| BO
    SO -->|handoff threshold| BA
    BO -->|confirmed package| BA
    BA --> HUM
    HUM -->|release| MA
    MA --> PR & AT & NO & SC & SO & PU & BO & BA
    SO & PU & BO & BA & LE & LO & CO & ST & PR -->|proposals| GU
    GU -->|ALLOW| CU
    GU -->|REVIEW| HUM
    CU -->|receipts| AT
    CU --> IN
    RA --> IN
    IN -->|reports, recommendations| MA
    IN --> HUM
```

## Operating loops

1. **Social lead loop:** Platform desk (Lens, Loop, Commons, Studio) triages DM or comment -> phone or email captured -> Atlas -> Nova -> Baton (HOT) or Sofia (WARM) -> Guardian -> Courier -> human -> Insight. Radar watches every inbox for anything unanswered.
2. **Speed-to-lead loop:** New FUB lead -> Atlas (60 s) -> Nova (2 min) -> HOT: Baton rotation starts in 60 s, Sofia sends one holding message if allowed. WARM: Sofia's 8-touch, 30-day cadence.
3. **Personalized listing loop:** Nova criteria -> Scout (up to 5 matches) -> Sofia asks one feedback question -> reply -> Nova updates criteria -> Scout refreshes within 24 h. Showing interest -> Booker -> Baton.
4. **Stale FUB reactivation loop:** Atlas flags eligible stale record -> Nova rebuilds context and missing facts -> Sofia continues the real conversation -> Booker or Pulse -> Insight.
5. **Seller-opportunity loop (PropStream):** Approved import -> Atlas provenance and dedupe -> Nova profile -> Sofia reviewed outreach with a neutral, property-centered opener -> Guardian -> Courier -> response -> Baton. Life-event data never appears in a message.
6. **Long-term nurture loop:** Nova timeline -> Pulse next-check date -> value-first reason -> Sofia -> reply -> Nova requalifies.
7. **Content loop:** Prism weekly plan (Sunday 18:00) -> platform desks adapt -> Guardian claims check -> human approval -> publish -> Radar measures -> Insight.
8. **Accountability loop:** Insight daily report 07:00, Monday leaderboard 08:00 -> Pace Setter lead-on/lead-off recommendations -> Isacc decides -> roster updated -> Baton rotation uses it.

The exact trigger, payload and deadline for every handoff is in `docs/01_HANDOFF_PROTOCOL.md`.

## Client care guarantees

1. Every inbound message gets a human or approved reply: 5 min HOT, 15 min WARM, 60 min nurture (inside contact hours). The existing FUB 1-hour pond reply watchdog stays as the backstop.
2. Every HOT lead has an accountable human owner within 15 minutes, or it becomes an incident.
3. No active contact goes longer than its stage limit without a touch (2 days for a new lead, 3 days for a hot lead, 7 days for warm).
4. Every promised follow-up becomes a dated task. Overdue by 60 minutes triggers action.
5. Every first conversation gets a recorded disposition within 24 hours.
6. Lead-on agents stay within one HOT offer of each other per week, so no agent feels skipped.

## Model strategy

Models are workers behind versioned adapters, not owners of the workflow. **Maestro owns state, the database owns facts, Guardian owns permission, Courier owns outside effects.** About two thirds of the work (sync, rules, scheduling, rotation, counting) is plain code and costs zero AI credits. Small models handle triage, mid-tier models handle drafting and extraction, the largest model handles weekly strategy reviews and hard conflicts. Details: `docs/05_RUNTIME_ARCHITECTURE.md`.

## Minimum activation gates

1. Synthetic golden tests pass for every agent.
2. FUB shadow results reconcile to source records for 7 consecutive days.
3. Consent, suppression, quiet hours, human takeover and kill switch tested end to end.
4. Listing display rights verified for the El Paso MLS.
5. Broker/attorney decisions recorded for: AI disclosure, texting consent, contact hours, call alerts.
6. A human can inspect evidence, approve, pause, correct and audit every action.
7. Live rollout starts with a small cohort (25 contacts) and daily adverse-outcome review for 14 days.

## Build order

| Phase | Weeks | What goes live | Why first |
|---|---|---|---|
| 0 | 1-2 | Maestro, Guardian, Courier, audit log, config. Move existing FUB jobs (claim accountability, daily report, reply watchdog) under Maestro | One control plane for everything |
| 1 | 2-4 | Atlas, Nova (shadow). Radar, Lens (read-only). Insight Day 0 report | Value in weeks: a daily "who needs attention" list |
| 2 | 4-8 | **Baton live** (messages only go to team members). Sofia draft-only (agents approve and send) | Baton is internal, low risk, and fixes speed-to-lead now |
| 3 | 8-12 | Booker, Scout. Sofia limited live after broker sign-off | Appointments are the scoreboard |
| 4 | 12-20 | Pulse, Prism, Commons, Loop, Studio | Nurture and content scale after conversion works |
| 5 | 20+ | Insight experiments, Phase 2 departments, white-label controls | Platform |

## Package contents

- `ROI_AI_WORKFORCE_MASTER.md` - this file
- `CLAUDE.md` - instructions for Claude Code when building and operating the system
- `config/policy.defaults.yaml` - every number; `config/roster.example.yaml` - team roster
- `docs/01_HANDOFF_PROTOCOL.md` - every trigger and handoff with deadlines
- `docs/02_CONVERSATION_BRAIN.md` - Connect, Convert, Close doctrine
- `docs/03_SOCIAL_DEPARTMENT.md` - platform desks, Meta Muse coexistence, inbox rules
- `docs/04_DATA_AND_ACCESS.md` - FUB API, credentials, platform APIs
- `docs/05_RUNTIME_ARCHITECTURE.md` - Mac Mini, Claude Code, cost control
- `agents/*.md` - 17 agent specs
- `.claude/skills/*/SKILL.md` - 17 operating skills plus the shared contract skill
- `ROI_AI_Workforce_Command_Map_v2.pdf` - visual map and charters
- `ROI_Strategy_Recommendations.pdf` - route and long-term recommendations
- `src/roi/` - v0.1 working code (shadow mode); start with `QUICKSTART.md`
- `roi dashboard` - live floor view of the agents working (`--demo` for a nonstop synthetic stream)
- `tests/` - golden and failure fixtures (`pytest`)
