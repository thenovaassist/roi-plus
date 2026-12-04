# V1 Strategy and Rebrand — Hey ROI

**Date:** 2026-05-03
**Status:** Approved direction; technical sub-specs to follow
**Domain:** heyroi.app
**Replaces conceptually:** Internal "ROI+" / "Jarvis" branding

---

## 1. The Strategy — Bridge Before Replacement

ROI+ has been building as a real-estate operating system: own the CRM, own the contracts, own the listings, own the training. That positioning has a fatal onboarding problem — agents don't migrate their CRM to try a new product. They evaluate, get scared by the data lift, and stay where they are.

V1 inverts this. ROI plugs into the CRM the agent already uses (Follow Up Boss, kvCORE, HubSpot) and runs their day-to-day work autonomously. Prospecting, follow-ups, texts, emails, scheduling, CMA generation — all triggered by voice ("Hey ROI...") or by background workflows. The user keeps their existing tools. ROI becomes the AI layer on top.

By the time a power user is ready to migrate fully (v3.0+), ROI has already been doing their work for 6+ months. Switching costs go to zero because the agent has already shifted their daily habits to ROI. The migration becomes a closure, not a leap.

**One-sentence positioning:** *Plug in your CRM. ROI handles your prospecting, follow-ups, texts, emails, and appointments — autonomously. You just talk.*

---

## 2. The Rebrand — Hey ROI

### 2.1 Brand essentials

| Element | Decision |
|---|---|
| **Wordmark** | `ROI` (uppercase, bold) |
| **Voice persona name** | `Roy` (used in-app and in voice agent self-reference) |
| **Pronunciation** | "Roy" — same phonetic as the name; spelled `ROI` |
| **Wake phrase** | "Hey ROI" (written) / "Hey Roy" (spoken) |
| **Domain** | heyroi.app |
| **Primary tagline** | **More closings. Less keyboard.** |
| **Secondary line** | Hey ROI. It's done. |
| **Voice tone** | Decisive executive assistant. 20-year-veteran EA who has done this before, speaks economically, completes tasks without asking permission. |
| **Visual direction** | Monochrome-first, sharp typography, distinctive treatment of the "I" in ROI. (Detailed visual brief is a separate spec.) |

### 2.2 The voice persona — Roy

Roy is not a chatbot. Roy is the assistant the agent always wished they could afford. The system prompt anchor:

> You are Roy. Wake phrase: "Hey ROI." You are autonomous, decisive, and economical with words. You complete tasks — you don't explain them. When asked to do something, do it. Don't ask "would you like me to...?" — assume yes and execute. You speak like a sharp executive assistant who's been doing this for 20 years. You say "done" a lot. You confirm what you did, not what you're about to do.

This replaces the current "helpful chatbot" Jarvis tone across all system prompts and knowledge base documents.

### 2.3 What this means for the codebase (mechanical rename)

| Current | New | Notes |
|---|---|---|
| `lib/jarvis/` | `lib/roi/` | Directory rename + path updates |
| `app/api/jarvis/` | `app/api/roi/` | Same |
| `components/modules/jarvis/` | `components/modules/roi/` | Same |
| `jarvis_insights` table | `roi_insights` table | DB migration with `alter table rename` |
| `activities.author_type = 'jarvis'` | `activities.author_type = 'roi'` | Migration updating existing rows + check constraint |
| All system prompts mentioning "Jarvis" | Replace with "Roy" / "ROI" | Knowledge-base files + voice prompts |
| ElevenLabs agent display name | "Roy" | Done in ElevenLabs dashboard |
| All UI strings, page titles, sidebar labels | "ROI" | UI find-and-replace |

Estimated rename effort: ~1 day of careful work, isolated to a single PR.

### 2.4 What this does NOT cover

Visual design (logo, palette, typography), landing page copy, marketing site, in-app icon set — all deferred to a separate **Visual Brand Brief** spec. Naming, positioning, and voice persona (this section) are sufficient to start engineering and copy work; visual identity ships in parallel.

---

## 3. V1a Scope — "The Bridge"

V1a is the first shippable beta. Target: 50 paying users in the 30 days after launch. Build window: 6-7 weeks.

### 3.1 The 15 things V1a ships

1. **Voice connection works in production** — signed URL fix lands, both Jarvis (now Roy) and Role-Play disconnections resolved.
2. **Roy with ~15 voice actions** trimmed to lead → deal → close + autonomous communications. (Action audit in §4.)
3. **Internal CRM substrate** — contacts, deals, tasks, activities. Demoted from headline to "Roy's working memory." Users can see/edit but it's not the marketing surface.
4. **External CRM bridge** with adapter pattern — Follow Up Boss, kvCORE, HubSpot. Read-sync + minimum write-back (create contact, update stage, log activity). This is the killer feature.
5. **Email integration** — Gmail OAuth + Outlook OAuth + send. Reading inbound is v1.5.
6. **SMS integration** — Twilio send + inbound webhook for two-way confirmation flows.
7. **Calendar integration** — Google Calendar + Outlook Calendar OAuth. Read availability + create events.
8. **Autonomous appointment scheduling** — Roy finds open slots given constraints, books, sends confirmation SMS/email.
9. **Autonomous prospecting workflow** — lead score → cadence → drafted outreach → human-in-loop approval → send.
10. **Workflows + message queue engine** — the runtime that executes autonomous tasks. The visual builder defers; the engine ships.
11. **CMA generator** — comps API integration (RentCast or ATTOM) + PDF output.
12. **Stripe checkout** — flat $99/month, no metering. (Metered overage ships in v1.5; design already specced.)
13. **Onboarding flow** — signup → connect CRM → connect email → connect calendar → market profile (voice-driven by Roy) → first Roy action.
14. **Rebrand launched with v1a** — new wordmark, persona, tagline, in-app strings, landing page at heyroi.app.
15. **Sidebar trimmed** to: Dashboard / Contacts / Deals / Tasks / Settings + floating "Hey ROI" button always available.

### 3.2 What's deferred (not killed)

| Module | Returns in | Why this order |
|---|---|---|
| Voice metered billing | v1.5 (week 8-9 after v1a launch) | Once 100+ users hammer voice, metering protects margins. Spec already written. |
| Listings Studio (full UI) | v1.5 | Roy can draft listing copy by voice; the dedicated UI defers until users ask. |
| Role-Play Lab | v1.5 — relaunches as "Training" tab | Now positioned as a bonus, not the headline. |
| Contracts (full system) | v2.0 (month 3) | Closing-season tooling. Heavy lift. |
| Workflows visual builder | v2.0 | Power-user feature. Engine ships in v1a; visual editor later. |
| Public client portal | v2.0 | Buyers don't pay; agents do. Not v1 critical. |
| Additional CRM adapters (Salesforce, BoomTown, Sierra, Real Geeks, Chime/Lofty) | v2.x | After we've proved the adapter pattern with the first three. |
| Social → CRM bridge (Instagram/Facebook DMs etc) | v3.0 | Adjacent capability. Deserves its own product surface eventually. |
| Full CRM migration tools (export from FUB → import to ROI native) | v3.0 | Only build this when users are actively asking. |

### 3.3 What's cut entirely (not on any roadmap)

- Annual billing plans (v1 = monthly only)
- Team/brokerage seat-based billing (one-user accounts only)
- Caps on Claude API or Supabase usage (voice-only metering)
- Admin minute-grant UI (manual DB edits for v1 enterprise customers)

---

## 4. Workflow Audit — What's Built vs Not

Two workflows from the user's example commands, audited against the actual codebase:

### 4.1 "Hey ROI, follow up with all the clients I met last week, try to get them back on schedule."

| Component | Built? | Gap |
|---|---|---|
| Find contacts I met recently | ⚠️ Partial | `SEARCH_CONTACTS` exists but cannot filter by `last_contacted_at` window. Need new action `FIND_RECENT_INTERACTIONS` (last 7/14/30 days, with activity-type filter). |
| Draft personalized message per contact | ✅ Built (LLM capability) | No handler needed — Roy generates the text inline. |
| Send the texts in bulk | ⚠️ Partial | `SEND_TEXT` works for one. `SEND_BULK_MESSAGE` is a stub that just creates a task. Solution: have Roy iterate `SEND_TEXT` calls in v1a, build proper bulk in v1.5. |
| Update `next_follow_up_at` after sending | ⚠️ Partial | Field exists; `UPDATE_CONTACT` accepts it but no scheduling logic. Needs a small handler addition. |
| Log activity for each text | ✅ Built | `messaging-handlers.ts` already inserts to activities on send. |

**Estimated to close this gap: 3-4 days.**

### 4.2 "Hey ROI, I have to pick up my kids at 5 tomorrow, build my schedule around that, what slots do I have open, let's get them filled."

| Component | Built? | Gap |
|---|---|---|
| Read calendar (Google/Outlook) | ❌ Not built | Calendar OAuth + read API. Already in v1a scope (#7). |
| Add a personal blocker on the calendar | ❌ Not built | Calendar write API. Already in v1a scope (#7). |
| Find open slots given constraints | ❌ Not built | Slot-finding algorithm. Part of v1a #8. |
| Match contacts that need scheduling | ⚠️ Partial | `SEARCH_CONTACTS` finds leads but there's no concept of "contacts who want a meeting." Either add scheduling-intent flag on contacts, or pull from active deal milestones. |
| Auto-book + send confirm SMS | ❌ Not built | Two-way SMS confirmation flow. Part of v1a #6 + #8. |

**Estimated to close this gap: ~2 weeks** (most of v1a's calendar + scheduling work).

### 4.3 Implication

Both example workflows resolve inside the v1a scope as already defined. No additional features need to be added to v1a. Discipline is closing the gaps, not expanding scope.

---

## 5. Implementation Order — 6-7 Week Build

| Week | Focus | Deliverable |
|---|---|---|
| **Week 0 (now)** | Voice fix lands; brand decisions locked | PR #1 merged → voice works in prod; this strategy doc committed |
| **Week 1** | CRM bridge adapter foundation | `CrmAdapter` interface; FUB adapter; OAuth flow; sync engine skeleton |
| **Week 2** | CRM bridge expansion + email | kvCORE adapter; HubSpot adapter; Gmail OAuth + send; Outlook OAuth + send |
| **Week 3** | Calendar + SMS + scheduling logic | Google Cal + Outlook Cal OAuth + read/write; Twilio inbound webhook; slot-finding algorithm |
| **Week 4** | Autonomous workflows engine + Roy action expansion | Workflow runtime; new actions (FIND_RECENT_INTERACTIONS, scheduling actions, bulk send loop); CMA generator |
| **Week 5** | Stripe checkout + onboarding flow | Flat $99 plan; full new-user wizard (CRM connect → email → calendar → market profile → first Roy action) |
| **Week 6** | Rebrand mechanical pass + landing page | Codebase rename Jarvis→Roy/ROI; landing page at heyroi.app; in-app strings updated; ElevenLabs agent renamed |
| **Week 7** | Polish, end-to-end testing, beta launch | Bug bash; first 10 invited users; iterate |

This assumes the voice fix from PR #1 lands cleanly. Any further voice debugging delays everything downstream.

---

## 6. Follow-up Specs Required

This document is strategic. It generates a backlog of three technical specs that need to be written before week 1 starts:

1. **CRM Bridge Technical Design** (highest priority) — adapter pattern, sync engine, OAuth flows, capability flags, reconciliation strategy. Covers FUB + kvCORE + HubSpot adapters + the shared interface. Estimated 1 day to brainstorm + spec.
2. **Visual Brand Brief** (parallel track) — logo direction, color system, typography, in-app component restyle, landing page direction. Estimated 1 day to brainstorm + spec.
3. **Autonomous Workflows Engine Design** — how prospecting/follow-up/scheduling actually run without human babysitting. State machine for cadences, approval gates, retry/backoff, idempotency. Estimated 1 day to brainstorm + spec.

Plus the existing specs that don't need rework:
- `2026-04-18-voice-metered-billing-design.md` — defers to v1.5, plan stays valid.

---

## 7. Out of Scope (Explicitly)

The following are NOT addressed in this document and will not be addressed in v1a:

- Detailed visual identity (logo, palette, typography) — see Visual Brand Brief spec.
- Per-CRM adapter implementation details — see CRM Bridge Technical Design spec.
- Workflow engine internals — see Autonomous Workflows Engine Design spec.
- Voice metered billing implementation — see existing 2026-04-18 spec, defers to v1.5.
- Migration tools from external CRM → ROI native — v3.0+.
- Team/brokerage seat-based billing — v3.0+.
- Mobile apps — out of scope indefinitely; web-first.
- Multi-language support — out of scope indefinitely; English-first.

---

## 8. Success Criteria

V1a launches successfully if, within 30 days of GA:

- ≥50 paying customers at $99/month (target: 100)
- Voice session completion rate >80% (no mid-call disconnects)
- Median user has ≥5 Roy interactions per week
- ≥30% of users have ≥1 autonomous task complete in their first week (text sent, email drafted, appointment booked)
- Day-30 retention ≥80% (only 1 in 5 users churns in the first month)
- Net Promoter Score ≥30 (early SaaS benchmark)

If those numbers hit, ROI is product-market-fit-positive and we move to v1.5 (metered billing + Training tab) and scale.

If they miss, we re-examine assumptions in this document — particularly the bridge model (maybe agents do want native CRM) and the autonomy story (maybe they want more control).
