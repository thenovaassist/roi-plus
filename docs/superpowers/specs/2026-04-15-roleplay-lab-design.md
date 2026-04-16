# Role-Play Lab — Design Spec

**Date:** 2026-04-15
**Status:** Approved
**Author:** Brainstorming session — Claude + Chato

---

## 1. Overview

The Role-Play Lab is a voice-based sales training module where agents practice real estate conversations with an AI partner. The AI plays realistic homeowners, buyers, sellers, and investors — complete with objections, skepticism, and emotional responses. After each session, the agent gets a star rating (1-5 stars) with positive-first feedback that builds confidence.

Two session types: **Scenario Library** (40 pre-built scenarios covering listing, buyer, wholesaling, prospecting, and difficult conversations) and **Deal-Informed** (Jarvis generates practice sessions from the agent's actual upcoming deals).

---

## 2. Core Mechanic

### Session Flow

1. Agent goes to `/training` → sees scenario library + AI-suggested practice
2. Picks a scenario (or accepts Jarvis suggestion based on upcoming deals)
3. Session starts → ElevenLabs agent plays the role-play character
4. Agent practices naturally via voice (3-8 minutes)
5. Agent ends session → transcript sent to Claude for scoring
6. Results screen: star ratings (overall + 4 categories), positive feedback, improvement tips, encouragement
7. Session saved, progress tracked, streaks maintained

### ElevenLabs Role-Play Agent

Same ElevenLabs infrastructure as Jarvis voice, but with a different persona per scenario. The agent receives:
- Character definition (name, personality, backstory, emotional state)
- Scenario context (property details, price, situation)
- Objections to raise at specific moments
- Difficulty calibration (how cooperative vs. resistant)

The character behaves realistically:
- Interrupts when frustrated
- Gives vague answers when uncertain
- Changes the subject when uncomfortable
- Pushes back on price
- Compares to other agents/investors
- Says "let me think about it"
- Expresses real emotions (fear, anger, sadness, excitement)

### Confidence Progression

Scenarios unlock progressively based on agent's average score:
- **Beginner** (12 scenarios): Always available. Warm leads, motivated sellers, cooperative buyers.
- **Intermediate** (16 scenarios): Unlocks at 3.0 avg star rating. Skeptical prospects, objections, negotiation.
- **Advanced** (12 scenarios): Unlocks at 3.5 avg star rating. Hostile sellers, emotional situations, competing offers.

Agent never feels thrown into the deep end.

---

## 3. Scoring + Star Rating System

### Star Rating (1.0 - 5.0, half-star increments)

- ⭐⭐⭐⭐⭐ (4.5-5.0) — Masterful. Ready for anything.
- ⭐⭐⭐⭐ (3.5-4.4) — Strong. Minor refinements.
- ⭐⭐⭐ (2.5-3.4) — Solid foundation. Key areas to improve.
- ⭐⭐ (1.5-2.4) — Needs work. Practice fundamentals.
- ⭐ (1.0-1.4) — Keep practicing. You'll get there.

### Four Scored Categories (each gets its own star rating)

| Category | What Claude evaluates | Weight |
|---|---|---|
| **Connection** | Rapport building, empathy, tone, active listening, matching energy | 25% |
| **Discovery** | NEPQ-style questions, understanding needs, uncovering motivation, open-ended questions | 25% |
| **Presentation** | Value proposition, market knowledge, specificity, confidence, tailored to client | 25% |
| **Close** | Asking for commitment, handling objections, establishing next steps, creating urgency | 25% |

Overall star = weighted average of 4 categories, converted to 0.5 increments.

### Claude Scoring Prompt

Claude receives the full transcript + scenario context and returns:
```json
{
  "overall_stars": 3.5,
  "connection": { "stars": 4.0, "positive": "...", "improve": "..." },
  "discovery": { "stars": 3.0, "positive": "...", "improve": "..." },
  "presentation": { "stars": 4.0, "positive": "...", "improve": "..." },
  "close": { "stars": 3.0, "positive": "...", "improve": "..." },
  "top_moments": ["exact quote that was great", "another great moment"],
  "overall_positive": "Here's what you crushed...",
  "overall_improve": "Here's how to level up...",
  "overall_encourage": "Keep going — you've improved..."
}
```

---

## 4. Positive-First Feedback Philosophy

### Celebrate → Refine → Encourage

Every session review follows this pattern:

**1. "Here's what you crushed"** (2-3 specific wins)
- Quotes the agent's exact words
- Explains WHY it was effective
- "When you said 'Tell me more about what happened with your last agent' — that's textbook NEPQ. The prospect opened up immediately."

**2. "Here's how to level up"** (1-2 refinements framed as upgrades)
- Never says "wrong" or "bad" — always "here's how to go from 4 to 5 stars"
- Provides an alternative script
- "You're already strong on discovery. Try pausing 2 seconds after they answer — it shows you're processing what they said."

**3. "Keep going"** (momentum builder)
- References improvement over time
- Streak recognition
- "You've improved 0.8 stars on Connection in the last week. Two more sessions like this and you'll be at 4.5+."

### Language rules — NEVER say:
- "You did this wrong" / "You failed" / "Poor performance"
- "You should have" / "That was bad" / "You missed"

### Language rules — ALWAYS say:
- "Great foundation — here's how to make it even stronger"
- "You nailed X — now imagine adding Y"
- "This is already working — the next level looks like..."
- "Most agents struggle with this — you're ahead of the curve"

---

## 5. Scenario Library (40 scenarios)

### Listing Side (10)

| # | Scenario | Difficulty | Focus | Objection Pattern |
|---|---|---|---|---|
| 1 | Listing Presentation — Warm Referral | Beginner | Presentation | None — rapport focus |
| 2 | Expired Listing Call | Intermediate | Discovery + Close | "Agents don't work" trust issue |
| 3 | FSBO Conversion | Intermediate | Discovery + Presentation | "I can sell it myself" |
| 4 | Price Reduction Talk | Intermediate | Presentation + Connection | "Zillow says it's worth more" |
| 5 | Commission Objection | Intermediate | Presentation + Close | "Your friend charges 4%" |
| 6 | Competing Agent | Advanced | All categories | "Why you over the others?" |
| 7 | Last Dollar Seller | Advanced | Connection + Presentation | "I won't take a penny less" |
| 8 | Overpriced & Won't Budge | Advanced | Discovery + Connection | 60 DOM, denial, blame |
| 9 | Low Appraisal on Listing | Intermediate | Connection + Presentation | Seller panicking |
| 10 | Seller Wants to Cancel | Advanced | Connection + Close | "I want out of the contract" |

### Buyer Side (10)

| # | Scenario | Difficulty | Focus | Objection Pattern |
|---|---|---|---|---|
| 11 | First-Time Buyer Consult | Beginner | Connection + Discovery | Nervous, overwhelmed |
| 12 | "Not Ready Yet" | Beginner | Discovery + Close | Stalling, noncommittal |
| 13 | "Waiting for Prices to Drop" | Intermediate | Presentation | Market timing fear |
| 14 | Offer Rejected | Beginner | Connection + Close | Discouraged, wants to quit |
| 15 | Appraisal Gap | Intermediate | Presentation + Close | Won't pay over appraisal |
| 16 | Buyer's Remorse in Option | Intermediate | Connection + Discovery | Second thoughts, anxiety |
| 17 | "Found It on Zillow" | Intermediate | Presentation | Wants to go direct |
| 18 | Multiple Offer Loss | Intermediate | Connection + Close | Lost 3rd bidding war |
| 19 | Commission Discount | Advanced | Presentation + Close | "Give us your commission back" |
| 20 | Relocation Buyer (Military) | Beginner | Discovery + Connection | Tight timeline, unfamiliar |

### Wholesaling / Investor (8)

| # | Scenario | Difficulty | Focus | Objection Pattern |
|---|---|---|---|---|
| 21 | Distressed Seller First Contact | Intermediate | Connection + Discovery | Pre-foreclosure, scared |
| 22 | "Your Offer Is Too Low" | Advanced | Presentation + Close | Cash at 70% ARV, insulted |
| 23 | "I Need to Think About It" | Intermediate | Close | Motivated but stalling |
| 24 | Probate Situation | Advanced | Connection + Discovery | Inherited, family conflict |
| 25 | Tired Landlord | Beginner | Discovery + Presentation | Bad tenants, wants out |
| 26 | Hoarder/Condition Objection | Intermediate | Connection | Embarrassed about condition |
| 27 | Competing Investor | Advanced | Presentation + Close | Shopping cash offers |
| 28 | Retail Price for Fixer | Advanced | Presentation | Delusional on as-is value |

### Prospecting Calls (7)

| # | Scenario | Difficulty | Focus | Objection Pattern |
|---|---|---|---|---|
| 29 | Cold Call — Expired | Advanced | Connection + Discovery | Hostile, hates agents |
| 30 | Cold Call — FSBO | Intermediate | Discovery + Presentation | Defenses up |
| 31 | Circle Prospecting | Beginner | Discovery + Close | Neighbor, casual |
| 32 | Past Client Referral Ask | Beginner | Connection + Close | Anniversary check-in |
| 33 | Open House Follow-Up | Beginner | Discovery + Close | Noncommittal buyer |
| 34 | Online Lead Follow-Up | Beginner | Connection + Discovery | 5-min response, qualifier |
| 35 | Door Knocking | Intermediate | Connection + Discovery | Face-to-face cold approach |

### Difficult Conversations (5)

| # | Scenario | Difficulty | Focus | Objection Pattern |
|---|---|---|---|---|
| 36 | Angry Seller | Advanced | Connection | Terrible feedback, blaming you |
| 37 | Divorce Listing | Advanced | Connection + Discovery | Both spouses disagree |
| 38 | Death in Family | Advanced | Connection | Deceased parent's home |
| 39 | "Your Marketing Isn't Working" | Intermediate | Presentation + Connection | Questioning your strategy |
| 40 | Dual Agency | Advanced | Presentation + Close | Ethics navigation |

### Scenario Tags (for search/filter)

`price-objection`, `commission-objection`, `not-ready`, `trust-issue`, `competing-offer`, `emotional`, `investor`, `first-time`, `follow-up`, `cold-call`, `negotiation`, `difficult-conversation`, `wholesaling`, `listing`, `buyer`, `prospecting`

---

## 6. Deal-Informed Sessions

Jarvis scans the agent's deals and upcoming activities to suggest relevant practice:

- Agent has a listing presentation Thursday → "Want to practice? I'll play a seller interviewing multiple agents."
- Agent needs to have a price reduction conversation → "Let's prep for the Chen price reduction. I'll play a seller who thinks Zillow is right."
- Agent has an expired listing prospect in the pipeline → "You're calling an expired listing tomorrow. Let's warm up."

The AI persona uses real deal data:
- Property address and price range
- Client concerns from notes
- Relevant objections based on deal type

Suggested sessions appear on:
- Command Center (Jarvis briefing: "Practice for your Chen listing presentation?")
- Training page (top section: "Recommended for you")
- Jarvis voice: "Hey Jarvis, help me prepare for the Garcia meeting"

---

## 7. Database

### roleplay_sessions table

```sql
create table public.roleplay_sessions (
  id uuid primary key default uuid_generate_v4(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  user_id uuid not null references public.users(id),

  -- Scenario info
  scenario_id text, -- from library (e.g. "listing_presentation_warm")
  scenario_title text not null,
  scenario_type text not null check (scenario_type in ('listing', 'buyer', 'wholesaling', 'prospecting', 'difficult')),
  difficulty text not null check (difficulty in ('beginner', 'intermediate', 'advanced')),
  deal_id uuid references public.deals(id), -- if deal-informed

  -- Scores (star ratings stored as decimals: 1.0 - 5.0)
  overall_stars numeric(2, 1) not null default 0,
  connection_stars numeric(2, 1) not null default 0,
  discovery_stars numeric(2, 1) not null default 0,
  presentation_stars numeric(2, 1) not null default 0,
  close_stars numeric(2, 1) not null default 0,

  -- Feedback
  feedback_positive text, -- "Here's what you crushed"
  feedback_improve text, -- "Here's how to level up"
  feedback_encourage text, -- "Keep going"
  top_moments text[], -- exact quotes that were great

  -- Session data
  transcript text, -- full conversation
  duration_seconds int,

  created_at timestamptz not null default now()
);

create index idx_roleplay_user on public.roleplay_sessions(user_id, created_at desc);
create index idx_roleplay_scenario on public.roleplay_sessions(scenario_id);
```

### roleplay_scenarios table (library)

```sql
create table public.roleplay_scenarios (
  id text primary key, -- e.g. "listing_presentation_warm"
  title text not null,
  description text not null,
  scenario_type text not null,
  difficulty text not null,
  focus_areas text[] not null, -- ['connection', 'presentation']
  tags text[] not null default '{}',
  persona_name text not null, -- "Maria"
  persona_backstory text not null, -- character description
  persona_instructions text not null, -- how to behave, objections to raise
  property_context text, -- property details for the scenario
  success_criteria text not null, -- what "good" looks like
  estimated_minutes int not null default 5,
  sort_order int not null default 0
);
```

The scenarios table is seeded with the 40 scenarios at migration time.

---

## 8. UI

### Training Page (`/training`)

**Header:** "Role-Play Lab" + streak counter ("🔥 5-day streak") + overall star average

**Recommended section (top):**
- Deal-informed suggestions from Jarvis: "Practice for your Chen presentation Thursday"
- Recently attempted scenarios that scored < 3.5 stars: "Try again — you scored 3.0 last time"

**Scenario grid/list:**
- Filter by type (Listing / Buyer / Wholesaling / Prospecting / Difficult) + difficulty + tags
- Each card: title, difficulty badge, type tag, best score (stars), times practiced
- Locked scenarios show lock icon + "Score 3.0 avg to unlock"
- Click → scenario brief → "Start Practice" button

### Session Page (`/training/session/[scenarioId]`)
- Scenario brief: title, character description, situation, what to aim for
- "Start" button → connects to ElevenLabs agent with role-play persona
- Live transcript during session
- "End Session" button → triggers scoring

### Results Page (`/training/results/[sessionId]`)
- Overall star rating (large, animated on reveal)
- 4 category stars in a row
- "What you crushed" section with quoted moments
- "Level up" section with specific tips + alternative scripts
- "Keep going" encouragement with streak/trend info
- "Try Again" and "Next Scenario" buttons
- Share score (optional — social proof for team leaderboards)

### Progress Page (`/training/progress`)
- Star rating trend chart (line graph over time)
- Category breakdown radar chart
- Streak calendar (like GitHub contribution graph)
- Total sessions, avg score, favorite scenario type
- Personal bests per scenario

---

## 9. Jarvis Integration

New voice actions:
- `START_ROLEPLAY` — "Let's practice a listing presentation"
- `SUGGEST_PRACTICE` — "What should I practice today?"
- `GET_TRAINING_STATS` — "What's my role-play average this week?"

---

## 10. What Ships Now vs. Later

### Ships Now
- roleplay_sessions + roleplay_scenarios tables (migration)
- 40 scenarios seeded in database
- Training page with scenario grid + filters
- Session page with ElevenLabs voice role-play
- Claude-powered scoring (4 categories, star ratings)
- Positive-first feedback with specific tips
- Results page with star display + feedback
- Basic progress tracking (sessions list, avg score)
- 3 Jarvis voice actions

### Ships Later
- Streak tracking with calendar visualization
- Radar chart for category breakdown
- Deal-informed session suggestions (needs more deal context)
- Difficulty progression (auto-unlock based on avg score)
- Team leaderboards (Team tier)
- Custom scenario creation
- Video recording of sessions (agent can review themselves)

---

## 11. Success Criteria

1. Agent picks "Expired Listing Call" → ElevenLabs plays a frustrated seller → 5 minute conversation → ends session
2. Results show 3.5 stars overall: Connection ⭐⭐⭐⭐, Discovery ⭐⭐⭐, Presentation ⭐⭐⭐⭐, Close ⭐⭐⭐
3. Feedback says: "You crushed the empathy — 'I understand how frustrating that must be' made them open up. To level up your close, try: 'What if I could show you exactly why it didn't sell and what we'd do differently?'"
4. Agent tries again, scores 4.0 — sees improvement
5. Agent says "Hey Jarvis, what should I practice?" → Jarvis suggests based on weak categories
6. 40 scenarios browseable, filterable by type/difficulty/tag
