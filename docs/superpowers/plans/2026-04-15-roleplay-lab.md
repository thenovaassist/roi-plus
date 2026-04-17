# Role-Play Lab — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the Role-Play Lab — 40-scenario voice training module with ElevenLabs AI role-play partner, Claude-powered star rating scoring (1-5 stars across 4 NEPQ categories), positive-first feedback, session history, and Jarvis integration.

**Architecture:** New `roleplay_scenarios` (seed data) and `roleplay_sessions` (user sessions) tables. ElevenLabs voice agent plays the role-play character with scenario-specific persona. After session, transcript sent to Claude for scoring. Results displayed with star ratings and actionable feedback. Follows existing patterns for data layer (queries/actions/hooks) and UI (shadcn components).

**Tech Stack:** Existing Next.js 16 + Supabase + Claude API + @elevenlabs/react stack. No new dependencies.

**Builds on:** All previous work. Spec: `docs/superpowers/specs/2026-04-15-roleplay-lab-design.md`

---

## File Structure

```
roi-plus/
├── supabase/migrations/
│   └── 00004_roleplay.sql                      # Tables + seed 40 scenarios
├── types/
│   └── database.ts                              # Add roleplay types
├── lib/
│   └── training/
│       ├── scenarios.ts                         # Scenario data + helpers
│       ├── queries.ts                           # Fetch scenarios, sessions
│       ├── actions.ts                           # Create session, save results
│       └── scoring.ts                           # Claude scoring prompt + parser
├── hooks/
│   ├── use-scenarios.ts                         # Scenario list + filters
│   └── use-training.ts                          # Sessions, stats, scoring
├── app/
│   ├── (dashboard)/training/
│   │   ├── page.tsx                             # Training home — scenario grid
│   │   ├── session/[scenarioId]/page.tsx        # Live voice session
│   │   └── results/[sessionId]/page.tsx         # Score + feedback display
│   └── api/training/
│       ├── score/route.ts                       # POST score a transcript
│       └── sessions/route.ts                    # GET list, POST create
├── components/modules/training/
│   ├── scenario-grid.tsx                        # Filterable scenario list
│   ├── scenario-card.tsx                        # Single scenario card
│   ├── scenario-filters.tsx                     # Type + difficulty filters
│   ├── roleplay-session.tsx                     # Voice session with ElevenLabs
│   ├── star-rating.tsx                          # Star display (1-5, half increments)
│   ├── score-results.tsx                        # Full results page content
│   ├── category-scores.tsx                      # 4 category star breakdown
│   ├── feedback-section.tsx                     # Positive/improve/encourage
│   └── session-history.tsx                      # Past sessions list
└── lib/jarvis/handlers/
    └── training-handlers.ts                     # 3 Jarvis actions
```

---

### Task 1: Database Migration + Types + Scenario Seed Data

**Files:**
- Create: `roi-plus/supabase/migrations/00004_roleplay.sql`
- Modify: `roi-plus/types/database.ts`

- [ ] **Step 1: Create the migration with scenario seed data**

Create `roi-plus/supabase/migrations/00004_roleplay.sql`:

```sql
-- Role-Play Lab tables

-- Scenario library (seeded with 40 scenarios)
create table public.roleplay_scenarios (
  id text primary key,
  title text not null,
  description text not null,
  scenario_type text not null check (scenario_type in ('listing', 'buyer', 'wholesaling', 'prospecting', 'difficult')),
  difficulty text not null check (difficulty in ('beginner', 'intermediate', 'advanced')),
  focus_areas text[] not null default '{}',
  tags text[] not null default '{}',
  persona_name text not null,
  persona_backstory text not null,
  persona_instructions text not null,
  property_context text,
  success_criteria text not null,
  estimated_minutes int not null default 5,
  sort_order int not null default 0
);

-- User training sessions
create table public.roleplay_sessions (
  id uuid primary key default uuid_generate_v4(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  user_id uuid not null references public.users(id),
  scenario_id text references public.roleplay_scenarios(id),
  scenario_title text not null,
  scenario_type text not null,
  difficulty text not null,
  deal_id uuid references public.deals(id),
  overall_stars numeric(2, 1) not null default 0,
  connection_stars numeric(2, 1) not null default 0,
  discovery_stars numeric(2, 1) not null default 0,
  presentation_stars numeric(2, 1) not null default 0,
  close_stars numeric(2, 1) not null default 0,
  feedback_positive text,
  feedback_improve text,
  feedback_encourage text,
  top_moments text[] default '{}',
  transcript text,
  duration_seconds int,
  created_at timestamptz not null default now()
);

create index idx_roleplay_user on public.roleplay_sessions(user_id, created_at desc);
create index idx_roleplay_scenario on public.roleplay_sessions(scenario_id);

-- RLS
alter table public.roleplay_scenarios enable row level security;
alter table public.roleplay_sessions enable row level security;

-- Scenarios are readable by everyone (public library)
create policy "scenarios_read_all" on public.roleplay_scenarios for select using (true);

-- Sessions scoped to organization
create policy "sessions_org_isolation" on public.roleplay_sessions
  for all using (organization_id = public.user_org_id());

-- Seed 40 scenarios
insert into public.roleplay_scenarios (id, title, description, scenario_type, difficulty, focus_areas, tags, persona_name, persona_backstory, persona_instructions, property_context, success_criteria, estimated_minutes, sort_order) values
-- LISTING SIDE (10)
('listing_warm_referral', 'Listing Presentation — Warm Referral', 'A homeowner referred by a past client wants to sell. They''re motivated but comparing you to one other agent.', 'listing', 'beginner', '{"presentation","connection"}', '{"listing"}', 'Linda', 'Linda is a 55-year-old empty nester. Her kids moved out and the house is too big. She was referred by her neighbor who you helped last year. She''s warm but wants to make sure you''re the right fit.', 'Be friendly and open. You like the agent already because of the referral. Ask about their marketing plan and how many homes they''ve sold nearby. You''re ready to list if they seem competent and caring. Mild price sensitivity — you think the home is worth $10K more than market.', '4 bed 3 bath, 2400 sqft, built 1998, good condition, El Paso Northeast', 'Build rapport, present market analysis, address price expectations gently, secure the listing appointment', 5, 1),

('listing_expired', 'Expired Listing Call', 'Calling a homeowner whose listing expired 30 days ago. They''re frustrated with their previous agent and skeptical of all agents now.', 'listing', 'intermediate', '{"discovery","close"}', '{"listing","trust-issue"}', 'Robert', 'Robert listed his home for 6 months with another agent. Zero offers. He blames the agent for overpricing but also thinks the market is bad. He''s angry and doesn''t want to hear another sales pitch.', 'Start hostile. Say "I''m not interested in another agent." Make them earn your trust. Ask what went wrong last time. If they show empathy and ask good questions, gradually open up. You DO want to sell but you''re burned. Push back on any generic promises.', '3 bed 2 bath, 1800 sqft, needs cosmetic updates, priced 15% over market last time', 'Acknowledge frustration, ask what went wrong, differentiate yourself, get permission to present a new strategy', 5, 2),

('listing_fsbo', 'FSBO Conversion', 'A for-sale-by-owner homeowner who listed 3 weeks ago. Few showings, no offers. They''re trying to save the commission.', 'listing', 'intermediate', '{"discovery","presentation"}', '{"listing","commission-objection"}', 'Steve', 'Steve is a DIY guy who thinks real estate agents are overpaid. He listed on Zillow FSBO 3 weeks ago, had 4 showings, no offers. His wife is getting frustrated. He won''t easily admit he needs help.', 'Be defensive about selling on your own. Say "I can do this myself." When they mention marketing or exposure, push back with "Zillow gets plenty of traffic." Only soften if they can show you concrete value you''re missing — like buyer agent access, negotiation skills, or pricing strategy.', '3 bed 2 bath, 1600 sqft, good condition, priced at Zestimate', 'Acknowledge their effort, identify what''s missing, demonstrate value without insulting their approach, offer a no-pressure CMA', 5, 3),

('listing_price_reduction', 'Price Reduction Conversation', 'Your listing has been on market 45 days with only 2 showings. The seller trusts Zillow more than your CMA. Time for the price reduction talk.', 'listing', 'intermediate', '{"presentation","connection"}', '{"listing","price-objection"}', 'Karen', 'Karen checks Zillow daily and texts you whenever the Zestimate changes. She''s convinced her home is worth $320K even though comps show $295K. She''s friendly but stubborn about price. She''ll blame the marketing before admitting to overpricing.', 'Start by asking why there haven''t been more showings — imply it''s a marketing problem. Push back on price reduction with "but Zillow says..." Use emotional attachment: "We put $40K into the kitchen." Only agree to reduce if they make a compelling, data-driven case.', '4 bed 2.5 bath, 2200 sqft, updated kitchen, Central El Paso', 'Use data compassionately, acknowledge their investment, show market reality vs. Zillow, agree on a new price strategy', 5, 4),

('listing_commission', 'Commission Objection', 'During a listing presentation, the seller asks you to reduce your commission because their friend''s agent charges less.', 'listing', 'intermediate', '{"presentation","close"}', '{"listing","commission-objection"}', 'David', 'David is a numbers guy — engineer by trade. He''s already spoken to another agent who offered 4% total commission. He likes you better personally but wants you to match the price. He''ll keep bringing up the other agent''s rate.', 'Be direct about wanting a lower commission. Say "The other agent will do it for 4%, can you match that?" Push back on value arguments with "but they said the same thing." Only accept if they can clearly show how their higher commission translates to a higher net for you.', '3 bed 2 bath, 1900 sqft, move-in ready, West El Paso', 'Demonstrate value over cost, show net-to-seller comparison, don''t cave on commission, win on expertise', 5, 5),

('listing_competing_agent', 'Competing Against Other Agents', 'You''re the second of three agents the seller is interviewing. They''re organized and asking tough comparison questions.', 'listing', 'advanced', '{"connection","discovery","presentation","close"}', '{"listing","competing-offer"}', 'Michael', 'Michael is a retired military officer (Fort Bliss). Methodical, organized, asks direct questions. He has a spreadsheet comparing agents. He''ll ask: how many homes have you sold here, what''s your marketing plan, what makes you different, what''s your average days on market. He respects competence and directness, hates fluff.', 'Be professional and direct. Ask pointed questions from your comparison spreadsheet. If they give vague answers, press harder. You respect confidence and specifics. Don''t tolerate generic responses like "I work hard" — ask for numbers, examples, proof.', '4 bed 3 bath, 2600 sqft, excellent condition, Northeast El Paso near Ft Bliss', 'Be specific with stats, show local expertise, differentiate clearly, earn the listing with competence not charm', 7, 6),

('listing_last_dollar', 'Last Dollar Seller', 'The seller has a specific number in mind and won''t budge — "I won''t take a penny less than $350K" even though the market says $315K.', 'listing', 'advanced', '{"connection","presentation"}', '{"listing","price-objection","negotiation"}', 'Patricia', 'Patricia needs exactly $350K to pay off her mortgage, cover closing costs, and have enough for a down payment on her next home. This isn''t stubbornness — it''s math. She''s anxious because if she can''t get that number, she''s stuck. She doesn''t fully understand that market value doesn''t care about her needs.', 'Be emotional about your number. Explain that you NEED $350K — it''s not greed, it''s necessity. Get upset if they suggest you''ll have to bring money to closing. Only listen if they approach this with empathy AND offer creative solutions (seller concessions, timing, finding a cheaper next home).', '3 bed 2 bath, 1700 sqft, original condition, Lower Valley El Paso', 'Show empathy for their situation, explain market reality gently, explore creative solutions, be honest about what''s possible', 6, 7),

('listing_overpriced', 'Overpriced & Won''t Budge', '60 days on market, zero offers, seller in complete denial. They blame everything except the price.', 'listing', 'advanced', '{"discovery","connection"}', '{"listing","price-objection","difficult-conversation"}', 'Frank', 'Frank is a retired contractor who built half the additions on his house himself. He knows what he spent and thinks that equals value. 60 days, 8 showings, zero offers. He''s blamed your photos, your open houses, the season, interest rates — everything except price. He''s starting to get angry.', 'Blame the marketing first. Say your photos aren''t good enough, you''re not doing enough open houses. When they bring up price, get defensive: "I know what I put into this house." Only budge if they can show you exactly what buyers are saying and present a clear pricing vs. showing data correlation.', '4 bed 2 bath, 2100 sqft, DIY additions, custom work throughout, East El Paso', 'Stay calm, use showing feedback data, present pricing-to-activity correlation, maintain relationship while being honest', 7, 8),

('listing_low_appraisal', 'Low Appraisal on Your Listing', 'Your listing is under contract at $340K but appraised at $320K. The seller is panicking and blaming you.', 'listing', 'intermediate', '{"connection","presentation"}', '{"listing","negotiation"}', 'Angela', 'Angela was thrilled when the offer came in at $340K. Now the appraisal is $320K and she feels like the rug was pulled out. She''s scared the deal will fall apart. She''s looking to you for solutions but also blaming you for pricing it at $340K if it was "only worth $320K."', 'Be scared and upset. Say "You told me it was worth $340K!" Ask what happens now. Express fear that the buyer will walk. Calm down if they explain the options clearly and show they have a plan. You need reassurance more than anything.', '3 bed 2 bath, 1850 sqft, under contract at $340K, appraised at $320K', 'Explain appraisal process, present options (dispute, renegotiate, split difference, seller concession), reassure and lead', 5, 9),

('listing_cancel', 'Seller Wants to Cancel Listing', 'At 90 days, the seller wants out of the listing agreement. They''re frustrated and have a friend who "knows an agent."', 'listing', 'advanced', '{"connection","close"}', '{"listing","trust-issue","difficult-conversation"}', 'James', 'James has been patient but 90 days with only 1 offer (low) has worn him down. His brother-in-law knows an agent at Keller Williams and keeps pushing him to switch. James doesn''t want to be rude but he''s lost confidence in you.', 'Be apologetic but firm. Say your brother-in-law has someone who might do better. Avoid conflict but make it clear you want to move on. If they can show a concrete plan for the next 30 days that''s different from what you''ve been doing, you''ll consider staying.', '3 bed 2 bath, 1600 sqft, needs updates, priced at market, Central El Paso', 'Acknowledge frustration, present a refreshed strategy, show what you''ll do differently, earn 30 more days', 6, 10),

-- BUYER SIDE (10)
('buyer_first_time', 'First-Time Buyer Consultation', 'A young couple buying their first home. They''re excited but nervous and don''t understand the process.', 'buyer', 'beginner', '{"connection","discovery"}', '{"buyer","first-time"}', 'Jessica & Marcus', 'Jessica and Marcus are in their late 20s, married 2 years, renting, ready to buy. Combined income $85K. They''ve been browsing Zillow for months but don''t know how the actual buying process works. They''re worried about hidden costs, getting ripped off, and making a bad decision.', 'Be enthusiastic but ask a lot of questions. "What are closing costs?" "Do we need 20% down?" "What if the inspection finds something bad?" You want to feel safe and guided. If the agent is patient and clear, you''ll trust them quickly.', 'Budget $200-250K, first-time buyer, El Paso market', 'Educate without condescending, understand their needs, qualify their budget, establish trust and next steps', 5, 11),

('buyer_not_ready', '"Not Ready Yet"', 'A buyer who keeps saying "we''re just looking" and won''t commit to the next step.', 'buyer', 'beginner', '{"discovery","close"}', '{"buyer","not-ready"}', 'Tyler', 'Tyler has been "looking" for 8 months. He browses Zillow every night. He came to an open house but keeps saying he''s not ready. The truth is he''s scared of commitment — not uninterested. He needs someone to help him see that waiting is costing him money.', 'Be noncommittal. Say "we''re just looking right now" and "maybe next year." Avoid committing to anything. If they ask what''s holding you back, be vague. Only open up if they ask genuinely curious questions about your situation rather than pushing for a showing.', 'Renter paying $1,400/mo, could qualify for $220K, El Paso', 'Uncover the real hesitation, show cost of waiting, create gentle urgency without pressure, get agreement on a first showing', 5, 12),

('buyer_market_timing', '"Waiting for Prices to Drop"', 'A buyer convinced the market is about to crash and wants to time the bottom.', 'buyer', 'intermediate', '{"presentation"}', '{"buyer","not-ready"}', 'Derek', 'Derek reads Reddit and watches YouTube real estate "experts." He''s convinced a crash is coming. He has $40K saved for a down payment and qualifies easily. He''s smart but paralyzed by analysis — always waiting for better data.', 'Cite specific YouTube channels and Reddit posts. Push back on any market positivity with "but the experts say..." Argue with data. Only change your mind if they can show local El Paso data specifically, not national trends.', 'Qualified buyer, $40K down, could buy $280K, watching market for 2 years', 'Use local market data, show opportunity cost of waiting, respect their research, present rent-vs-buy math', 5, 13),

('buyer_offer_rejected', 'Offer Rejected — Buyer Discouraged', 'Your buyer''s offer was rejected. They''re frustrated and thinking about giving up.', 'buyer', 'beginner', '{"connection","close"}', '{"buyer","negotiation"}', 'Samantha', 'Samantha loved the house on Dyer St. She offered $5K over asking and still lost to a cash buyer. This is the second time she''s lost. She''s emotional and saying "maybe this isn''t meant to be." She needs encouragement and a strategy.', 'Be sad and frustrated. Say "this always happens to us." Question whether you''ll ever find a home. You need empathy first, then a plan. If they jump straight to "let''s find another house" without acknowledging your feelings, you''ll shut down.', 'Lost offer on 3 bed home at $245K, competing against cash buyers', 'Validate emotions, explain why it happened, adjust strategy for next offer, rebuild confidence and excitement', 4, 14),

('buyer_appraisal_gap', 'Appraisal Gap — Buyer Won''t Pay Over', 'Home appraised $15K under contract price. Buyer doesn''t want to bring extra cash.', 'buyer', 'intermediate', '{"presentation","close"}', '{"buyer","negotiation","price-objection"}', 'Carlos', 'Carlos offered $265K, appraisal came back at $250K. He''s a first-time buyer and doesn''t understand why he should pay more than "what it''s worth." He has the cash but doesn''t want to feel like he''s overpaying.', 'Be firm that you won''t pay $15K over what the bank says it''s worth. Say "if the bank says it''s worth $250K, that''s what it''s worth." Only consider it if they can explain appraised value vs. market value clearly and show comparable recent sales.', 'Under contract at $265K, appraised at $250K, buyer has cash to cover gap', 'Explain appraisal vs. market value, present options, negotiate with seller for concessions, guide to best decision', 5, 15),

('buyer_remorse', 'Buyer''s Remorse in Option Period', 'Buyer under contract is having second thoughts and wants to back out during option period.', 'buyer', 'intermediate', '{"connection","discovery"}', '{"buyer","emotional"}', 'Amanda', 'Amanda got excited and went under contract fast. Now 3 days in, she''s scared. Her mom said she''s paying too much. Her friend said the neighborhood isn''t great. She can''t sleep. She wants out but also doesn''t want to lose the earnest money.', 'Be anxious and conflicted. List all your fears: "my mom says it''s too much," "what if the neighborhood gets worse," "what if I lose my job." You WANT someone to address each fear specifically, not just say "it''ll be fine." If they dismiss your concerns, you''ll definitely back out.', 'Under contract at $235K, option period day 3 of 10, $500 option fee', 'Listen to every concern, address each specifically, provide data/reassurance, help them make a confident decision either way', 5, 16),

('buyer_zillow', '"We Found It on Zillow — Going Direct"', 'Buyer wants to contact the listing agent directly to cut you out.', 'buyer', 'intermediate', '{"presentation"}', '{"buyer","commission-objection"}', 'Ryan', 'Ryan found a house on Zillow and wants to call the listing agent directly because "we don''t need two agents." He thinks he''ll get a better deal without a buyer''s agent taking a commission. He doesn''t understand dual agency risks.', 'Be confident in your plan. Say "we don''t need a buyer''s agent — the listing agent can help us and we''ll save money." Push back on any explanation with "but it''s simpler this way." Only listen if they can clearly explain the risks of not having representation.', 'Interested in specific home at $310K, wants to go direct to listing agent', 'Explain buyer agent value, dual agency risks, who actually pays commission, why representation matters', 5, 17),

('buyer_multiple_offer_loss', 'Lost Another Bidding War', 'Third multiple offer situation lost. Buyer is exhausted and angry.', 'buyer', 'intermediate', '{"connection","close"}', '{"buyer","competing-offer","emotional"}', 'Nicole', 'Nicole has lost 3 homes in bidding wars over 2 months. She''s angry, exhausted, and starting to blame you. "Why can''t you get us a home?" She''s comparing herself to friends who bought easily last year. She''s one loss away from giving up entirely.', 'Be angry and blame the agent. "My friend got a house on their first offer." "What are you doing wrong?" You need them to take ownership of a new strategy, not just apologize. If they present a concrete plan (escalation clause, pre-inspection, flexible terms), you''ll listen.', 'Losing offers in $240-280K range, competing against 3-5 offers each time', 'Acknowledge exhaustion, take responsibility, present winning strategies (escalation, flexibility, timing), recommit', 5, 18),

('buyer_commission_discount', 'Buyer Wants Commission Kickback', 'Buyer asks you to give back part of your commission to reduce their costs.', 'buyer', 'advanced', '{"presentation","close"}', '{"buyer","commission-objection","negotiation"}', 'Brian', 'Brian is a financial analyst. He''s calculated that your 2.5% commission on a $300K home is $7,500. He wants you to give back $3,000 as a closing cost credit. He''s done this with other service providers and sees it as standard negotiation.', 'Be logical and data-driven. Present your math: "Your commission is $7,500 — can you credit $3,000 to our closing costs?" Push back on value arguments with "I respect your work, but this is a negotiation." You''ll budge only if they offer something in return (future referrals, testimonial).', 'Buying at $300K, wants $3K credit from buyer agent commission', 'Demonstrate full value of service, negotiate respectfully, hold firm or offer creative alternatives, maintain relationship', 5, 19),

('buyer_relocation', 'Military Relocation Buyer', 'Active duty military family relocating to Fort Bliss. Tight timeline, unfamiliar with El Paso.', 'buyer', 'beginner', '{"discovery","connection"}', '{"buyer","first-time"}', 'Sergeant Williams', 'Sgt. Williams and his wife are PCSing to Fort Bliss in 6 weeks. They''ve never been to El Paso. They need to find a home fast but don''t want to make a mistake. BAH is $1,800/mo. They have 2 kids (ages 5 and 8) so schools matter. They''re stressed about the move and need guidance.', 'Be stressed about timeline. Ask lots of questions about neighborhoods, schools, commute to Bliss. You need someone who knows the area well. If they can explain Northeast vs. Eastside vs. West and give school recommendations, you''ll trust them. Time is your biggest pressure.', 'BAH $1,800/mo, budget $250-300K, 2 kids, need schools, 6 weeks to find home', 'Demonstrate El Paso expertise, understand military needs, present neighborhood options, create efficient showing plan', 5, 20),

-- WHOLESALING / INVESTOR (8)
('wholesale_distressed', 'Distressed Seller First Contact', 'Pre-foreclosure homeowner answering a cold text/call for the first time. Scared and distrustful.', 'wholesaling', 'intermediate', '{"connection","discovery"}', '{"investor","emotional","cold-call"}', 'Maria', 'Maria is 3 months behind on her mortgage. She got your text and almost didn''t respond. She''s ashamed of her situation, scared of losing her home, and suspicious that you''re trying to take advantage of her. She has equity but doesn''t know it.', 'Be quiet and guarded. Give short answers. Ask "how did you get my number?" Be suspicious of any offer. Only open up if they show genuine empathy and don''t immediately pitch an offer. If they mention your foreclosure status bluntly, shut down.', '3 bed 1 bath, 1200 sqft, owes $120K, worth $195K, 3 months behind', 'Lead with empathy, never mention foreclosure first, ask about their situation, explore options together, offer help not a deal', 6, 21),

('wholesale_low_offer', '"Your Offer Is Insulting"', 'Cash offer at 70% ARV. The seller is offended and compares to Zillow value.', 'wholesaling', 'advanced', '{"presentation","close"}', '{"investor","price-objection","negotiation"}', 'Tony', 'Tony inherited a fixer-upper from his uncle. You offered $140K cash — Zillow says $210K. He doesn''t understand ARV, repair costs, or investor math. He just sees you trying to "steal" his uncle''s house.', 'Be insulted. "That''s $70K below Zillow!" Compare to retail listings on Zillow. Call the offer disrespectful. Only listen if they walk you through the math clearly: repair costs, holding costs, investor profit, and show you what a retail listing timeline looks like vs. cash close in 2 weeks.', '3 bed 1 bath, 1100 sqft, needs $45K in repairs, ARV $210K', 'Explain investor math clearly, show repair cost breakdown, compare timelines, present cash-close benefits', 6, 22),

('wholesale_think_about_it', '"I Need to Think About It"', 'Motivated seller who likes your offer but stalls. They might lose the deal by waiting.', 'wholesaling', 'intermediate', '{"close"}', '{"investor","not-ready"}', 'Diane', 'Diane wants to sell but every decision is hard for her. She''s been in the house 30 years. Her late husband bought it. The offer is fair and she knows it, but she keeps saying "let me think about it" and "let me talk to my son." Each delay risks the deal.', 'Be genuinely undecided. You like the offer but you''re scared of change. Say "let me sleep on it" and "my son wants to look at it." You DON''T want to be pressured — if they push too hard you''ll say no. But if they''re patient and understanding while creating gentle urgency, you''ll agree.', '3 bed 1 bath, 1400 sqft, estate situation, good condition for age', 'Create gentle urgency without pressure, understand emotional attachment, respect their timeline, keep door open', 5, 23),

('wholesale_probate', 'Probate — Family Disagreement', 'An inherited property where siblings disagree on what to do. You''re talking to one of three heirs.', 'wholesaling', 'advanced', '{"connection","discovery"}', '{"investor","emotional","difficult-conversation"}', 'Christina', 'Christina is one of 3 siblings who inherited their father''s house. She wants to sell quickly. Her brother wants to keep it as a rental. Her sister doesn''t care but won''t sign anything. Dad died 6 months ago and the grief is still fresh. The house has deferred maintenance.', 'Be emotional about your dad. Get teary when talking about the house. Say your brother is being difficult. You want to sell but feel guilty. If they show genuine care about your family situation (not just the deal), you''ll work with them to convince your siblings.', '4 bed 2 bath, 1800 sqft, deferred maintenance, estimated $180K value, 3 heirs', 'Navigate family dynamics sensitively, understand each sibling''s position, offer solutions that work for all, be patient', 7, 24),

('wholesale_tired_landlord', 'Tired Landlord', 'A landlord with a 20-year rental property who''s exhausted by tenants and maintenance.', 'wholesaling', 'beginner', '{"discovery","presentation"}', '{"investor"}', 'Greg', 'Greg bought a rental property 20 years ago. It''s been nothing but headaches — bad tenants, midnight calls, $8K in repairs last year. He makes $200/month net. He''s tired but unsure what the property is worth or if selling makes sense financially.', 'Be tired and frustrated. Tell stories about terrible tenants. Say "I should have sold this years ago." You''re open to selling but want to make sure you''re not leaving money on the table. If they can show you the math on what you''re actually earning vs. what you''d make selling, you''ll be interested.', 'Single family rental, 3 bed 1 bath, tenant-occupied, rents for $1,100/mo, worth $165K', 'Listen to landlord war stories, present selling vs. holding math, make the process easy, handle tenant situation', 5, 25),

('wholesale_condition', 'Embarrassed About Property Condition', 'Seller knows the house is in terrible shape and is embarrassed to show it.', 'wholesaling', 'intermediate', '{"connection"}', '{"investor","emotional"}', 'Dorothy', 'Dorothy is 75 and has lived alone since her husband died 8 years ago. The house has declined — clutter everywhere, roof leak in the back bedroom, outdated everything. She''s embarrassed and almost canceled this meeting twice. She needs to move to assisted living but can''t face the house.', 'Be embarrassed and apologize for the mess. Say "I know it''s bad" multiple times. Watch their face for judgment. If they react negatively to the condition, shut down. If they''re compassionate and make you feel okay, you''ll open up about wanting to move to assisted living.', '2 bed 1 bath, 1000 sqft, significant deferred maintenance, hoarding tendencies, needs extensive cleanout', 'Zero judgment, compassion first, see past the condition to the person, make them feel comfortable, offer to handle everything', 6, 26),

('wholesale_competing_investor', 'Competing Cash Offer', 'The seller is shopping your offer against another investor. They want the best deal.', 'wholesaling', 'advanced', '{"presentation","close"}', '{"investor","competing-offer","negotiation"}', 'Marcus', 'Marcus has two cash offers on his vacant property. Yours is $145K, the other is $150K. But he doesn''t know much about the other buyer''s track record. He''s motivated — wants to close fast — but $5K is $5K.', 'Be direct: "The other guy offered $150K. Can you beat it?" Don''t reveal details about the other buyer. Push for the highest number. But you also care about certainty of close — if they can prove they close fast and don''t re-trade, that''s worth something.', 'Vacant lot with teardown, 0.25 acres, two cash offers', 'Differentiate on certainty, speed, and reputation vs. price alone, show proof of past closes, create urgency', 5, 27),

('wholesale_retail_price', 'Wants Retail Price for Fixer', 'Seller has a property needing $50K in repairs but wants full market value as-is.', 'wholesaling', 'advanced', '{"presentation"}', '{"investor","price-objection"}', 'Lawrence', 'Lawrence bought this house as an investment 5 years ago and never fixed it up. He paid $130K and has seen the neighborhood appreciate. Now he wants $220K — the price of renovated homes on the street — for a house that needs $50K+ in work. He doesn''t understand that condition matters.', 'Be firm on your price. Point to renovated comps on Zillow. Say "the house down the street sold for $225K." When they mention repairs, say "it''s not that bad." Refuse to accept a lower number unless they walk you through every repair cost with specifics and prove the renovation gap.', '3 bed 1 bath, 1300 sqft, needs roof, HVAC, kitchen, bathrooms, flooring — $50K+ rehab', 'Walk through repair costs item by item, show as-is vs. renovated comps, present ARV math, be firm but educational', 6, 28),

-- PROSPECTING CALLS (7)
('prospect_cold_expired', 'Cold Call — Expired Listing', 'First call to an expired listing. The homeowner is hostile and tired of agent calls.', 'prospecting', 'advanced', '{"connection","discovery"}', '{"cold-call","trust-issue","listing"}', 'Veronica', 'Veronica''s listing expired yesterday. She''s already gotten 15 calls from agents. She''s furious. She answers with "If you''re another agent, I''m hanging up." You have 10 seconds to earn 30 more seconds.', 'Answer with hostility: "Another agent? I''m hanging up." Give them exactly 10 seconds. If they say something genuinely different — NOT "I can sell your home" — you might listen for 30 more seconds. You''ve heard every pitch. Surprise me or I''m gone.', 'Expired yesterday, 4 bed 3 bath, overpriced by 8%, Northeast El Paso', 'Pattern interrupt in 10 seconds, earn permission to talk, ask one great question, get agreement to meet', 4, 29),

('prospect_cold_fsbo', 'Cold Call — New FSBO', 'Calling a FSBO who listed yesterday. Their defenses are up but they''re brand new to selling.', 'prospecting', 'intermediate', '{"discovery","presentation"}', '{"cold-call","listing"}', 'Rachel', 'Rachel just put up a Zillow FSBO listing yesterday. She''s optimistic and believes selling is easy. She doesn''t want to hear from agents but she''s not hostile — just dismissive. She doesn''t know what she doesn''t know.', 'Be polite but dismissive. Say "Thanks but we''re handling it ourselves." If they ask questions about your marketing plan or how you''re reaching buyers, stumble a bit — you haven''t thought it through. If they offer helpful insight without being pushy, you might ask a follow-up question.', 'Listed FSBO yesterday, 3 bed 2 bath, priced at Zestimate, no professional photos', 'Be helpful not salesy, ask about their plan, identify gaps gently, offer value without pressure, plant seeds', 5, 30),

('prospect_circle', 'Circle Prospecting — Neighbor of Recent Sale', 'Calling neighbors of a home you just sold on their street.', 'prospecting', 'beginner', '{"discovery","close"}', '{"cold-call","prospecting"}', 'Tom', 'Tom lives 3 houses down from a home you just sold. He''s mildly curious about what it sold for but not thinking about moving. He''s a friendly retiree who likes to chat. He might know someone thinking of selling.', 'Be friendly and chatty. You''re curious about the sale price — "what did it go for?" You''re not thinking of selling yourself but your neighbor Martha mentioned she might be. You''re happy to talk if they''re not pushy.', '3 bed 2 bath, Tom''s home estimated at $245K, long-time resident', 'Share the recent sale news, ask about the neighborhood, identify anyone thinking of moving, offer a free home value, be neighborly', 4, 31),

('prospect_referral', 'Past Client — Referral Ask', 'One-year anniversary check-in with a past client. Building the referral relationship.', 'prospecting', 'beginner', '{"connection","close"}', '{"follow-up","prospecting"}', 'Elena', 'Elena bought her home through you exactly one year ago. She loves the house and had a great experience. She''s happy to hear from you but doesn''t naturally think to refer people — she needs a gentle prompt.', 'Be warm and happy to hear from them. Talk about how much you love the house. Mention that your coworker just started looking for a home. If they ask for the referral naturally and make it easy, you''ll connect them. Don''t respond well to "do you know anyone looking to buy or sell?" — too scripted.', 'Past client, closed 1 year ago, $260K purchase, happy customer', 'Check in genuinely, ask about the home, transition naturally to referral ask, make it easy to refer, express gratitude', 4, 32),

('prospect_open_house', 'Open House Follow-Up', 'Following up with someone who came to your open house 2 days ago. They seemed interested but left without committing.', 'prospecting', 'beginner', '{"discovery","close"}', '{"follow-up","buyer"}', 'Lisa', 'Lisa came to your open house on Sunday. She spent 20 minutes looking around and asked about the neighborhood. She left her name and phone number on the sign-in sheet. She IS looking but doesn''t have an agent yet and isn''t sure if she''s ready.', 'Be pleasant but noncommittal. Say "we''re still early in our search." You liked the house but aren''t sure about the price. If they ask good qualifying questions and seem helpful rather than pushy, you''ll agree to see a couple more homes.', 'Open house visitor, interested in $250K range, no agent yet', 'Reference the specific open house, ask what they liked, qualify their timeline and budget, offer to show similar homes', 4, 33),

('prospect_online_lead', 'Online Lead — 5 Minute Response', 'A Zillow/Realtor.com inquiry just came in. Speed to lead — calling within 5 minutes.', 'prospecting', 'beginner', '{"connection","discovery"}', '{"follow-up","buyer"}', 'Jordan', 'Jordan just clicked "Contact Agent" on a Zillow listing 5 minutes ago. They''re browsing casually at work. They didn''t expect an immediate call and are slightly caught off guard. They''re interested but very early stage.', 'Be surprised by the fast call. "Oh wow, that was fast." You were just browsing. You''re interested in that specific property but you''re not sure about your timeline. You''re at work so you can''t talk long. If they''re efficient and helpful in 2 minutes, you''ll agree to a follow-up.', 'Inquired on 3 bed 2 bath at $275K, browsing from work', 'Acknowledge the inquiry, be efficient, qualify quickly, don''t overwhelm, set up a proper follow-up call', 3, 34),

('prospect_door_knock', 'Door Knocking — Cold Approach', 'Knocking on doors in a target neighborhood. Face-to-face cold approach.', 'prospecting', 'intermediate', '{"connection","discovery"}', '{"cold-call","prospecting"}', 'George', 'George opens the door and sees someone he doesn''t know. He''s cautious — could be a solicitor, religious group, or salesperson. He''s polite but guarded. He''s lived here 25 years and isn''t thinking about selling. His wife might feel differently.', 'Be cautious when opening the door. Ask "can I help you?" Don''t immediately warm up. If they''re direct about why they''re there and mention the neighborhood specifically (not generic), you''ll chat. Mention your wife has talked about downsizing. Don''t give out personal info easily.', 'Long-time homeowner, 4 bed 3 bath, 25 years ownership, high equity', 'Be direct about why you''re there, mention recent neighborhood activity, ask about their plans, leave something valuable behind', 5, 35),

-- DIFFICULT CONVERSATIONS (5)
('difficult_angry_seller', 'Angry Seller — Bad Showing Feedback', 'Your seller got harsh feedback from a showing. They''re angry and blaming you personally.', 'difficult', 'advanced', '{"connection"}', '{"difficult-conversation","emotional","listing"}', 'Rebecca', 'Rebecca''s home just had a showing where the buyer''s agent left brutal feedback: "outdated kitchen, small yard, overpriced." Rebecca is furious and taking it personally — this is her home, her life, her memories. She''s yelling and threatening to fire you.', 'Be angry and personal. "They said my kitchen is outdated? I just painted the cabinets!" Yell about the feedback. Blame the agent for not screening better buyers. Calm down ONLY if they validate your feelings first, then redirect to constructive action. Do NOT respond well to logic while you''re emotional.', '3 bed 2 bath, 1999 kitchen, small lot, listed at market price', 'Let them vent, validate emotions, separate personal feelings from market feedback, turn feedback into actionable improvements', 5, 36),

('difficult_divorce', 'Divorce Listing — Spouses Disagree', 'Both spouses present. They disagree on price, timeline, and whether to sell at all.', 'difficult', 'advanced', '{"connection","discovery"}', '{"difficult-conversation","emotional","listing"}', 'Mark & Sarah', 'Mark wants to sell immediately at any price to be done. Sarah wants top dollar and isn''t ready emotionally. They interrupt each other. There''s visible tension. You''re caught in the middle and need to serve both clients fairly.', 'Mark: Be impatient. "Just sell it, I don''t care about the price." Interrupt Sarah. Sarah: Be emotional. "This is our children''s home." Push for a higher price. Disagree with Mark openly. Both of you: agree only if the agent can find middle ground and makes you both feel heard.', '4 bed 3 bath, joint property, divorce filing in progress', 'Listen to both equally, find common ground, present options that serve both interests, remain neutral and professional', 7, 37),

('difficult_death', 'Death in Family — Selling Parent''s Home', 'An adult child selling their deceased parent''s home. Grief is fresh and decisions are hard.', 'difficult', 'advanced', '{"connection"}', '{"difficult-conversation","emotional"}', 'Catherine', 'Catherine''s mother passed away 3 months ago. She needs to sell Mom''s house but can barely walk through it without crying. Every room has memories. She feels guilty about selling — like she''s erasing her mother. She needs someone who understands this isn''t just a transaction.', 'Be emotional. Cry when talking about Mom. Say "I feel like I''m selling her memory." Take long pauses. You need someone who gives you space and doesn''t rush you. If they mention price or market too early, you''ll feel like they only care about the commission. Empathy first, business later.', 'Mom''s house, 3 bed 2 bath, 1975, everything original, filled with personal belongings', 'Lead with compassion, give space for grief, don''t rush the process, offer to help with personal property, make it about honoring their mother', 7, 38),

('difficult_marketing', '"Your Marketing Isn''t Working"', 'Seller at 30 days questioning your entire strategy. Demanding changes and threatening to leave.', 'difficult', 'intermediate', '{"presentation","connection"}', '{"difficult-conversation","listing"}', 'Victor', 'Victor is a marketing executive. He thinks he knows marketing better than you (he might). At 30 days with limited showings, he wants to see your analytics, your social media reach, your advertising spend. He''s comparing you to how he''d market a product launch.', 'Be analytical and demanding. Ask for metrics: "How many views did the listing get? What''s the click-through rate? How many social impressions?" Compare to industry benchmarks. If they can show data and have a plan to improve, you''ll stay. If they get defensive, you''ll fire them.', '3 bed 2 bath, well-staged, professional photos, 30 DOM, 6 showings', 'Come prepared with data, acknowledge what''s working vs. not, present an updated marketing plan, speak their language', 6, 39),

('difficult_dual_agency', 'Dual Agency — Ethical Navigation', 'You have a buyer interested in your own listing. Both parties want you to represent them.', 'difficult', 'advanced', '{"presentation","close"}', '{"difficult-conversation","negotiation"}', 'Jennifer (Buyer)', 'Jennifer found your listing online and came to the open house. She loves it and wants you to represent her since you know the property best. She doesn''t fully understand the conflict of interest. She''s trusting and assumes you''ll look out for her.', 'Be trusting and enthusiastic. "You know the house best — I want you to represent me!" Don''t understand the conflict until they explain it. Ask "whose side are you on?" once they mention dual agency. You''re fine with it if they''re transparent about the limitations.', 'Your listing at $285K, buyer pre-approved for $300K, both parties like each other', 'Explain dual agency clearly, disclose limitations, present alternatives (refer buyer), let client decide with full information', 6, 40);
```

- [ ] **Step 2: Add TypeScript types**

Read `roi-plus/types/database.ts`. Add `roleplay_scenarios` and `roleplay_sessions` types.

For `roleplay_scenarios`:
```typescript
roleplay_scenarios: {
  Relationships: [];
  Row: {
    id: string;
    title: string;
    description: string;
    scenario_type: "listing" | "buyer" | "wholesaling" | "prospecting" | "difficult";
    difficulty: "beginner" | "intermediate" | "advanced";
    focus_areas: string[];
    tags: string[];
    persona_name: string;
    persona_backstory: string;
    persona_instructions: string;
    property_context: string | null;
    success_criteria: string;
    estimated_minutes: number;
    sort_order: number;
  };
  Insert: {
    id: string;
    title: string;
    description: string;
    scenario_type: "listing" | "buyer" | "wholesaling" | "prospecting" | "difficult";
    difficulty: "beginner" | "intermediate" | "advanced";
    focus_areas: string[];
    tags?: string[];
    persona_name: string;
    persona_backstory: string;
    persona_instructions: string;
    property_context?: string | null;
    success_criteria: string;
    estimated_minutes?: number;
    sort_order?: number;
  };
  Update: {
    title?: string;
    description?: string;
    persona_instructions?: string;
    sort_order?: number;
  };
};
```

For `roleplay_sessions`:
```typescript
roleplay_sessions: {
  Relationships: [];
  Row: {
    id: string;
    organization_id: string;
    user_id: string;
    scenario_id: string | null;
    scenario_title: string;
    scenario_type: string;
    difficulty: string;
    deal_id: string | null;
    overall_stars: number;
    connection_stars: number;
    discovery_stars: number;
    presentation_stars: number;
    close_stars: number;
    feedback_positive: string | null;
    feedback_improve: string | null;
    feedback_encourage: string | null;
    top_moments: string[] | null;
    transcript: string | null;
    duration_seconds: number | null;
    created_at: string;
  };
  Insert: {
    id?: string;
    organization_id: string;
    user_id: string;
    scenario_id?: string | null;
    scenario_title: string;
    scenario_type: string;
    difficulty: string;
    deal_id?: string | null;
    overall_stars?: number;
    connection_stars?: number;
    discovery_stars?: number;
    presentation_stars?: number;
    close_stars?: number;
    feedback_positive?: string | null;
    feedback_improve?: string | null;
    feedback_encourage?: string | null;
    top_moments?: string[] | null;
    transcript?: string | null;
    duration_seconds?: number | null;
    created_at?: string;
  };
  Update: {
    overall_stars?: number;
    connection_stars?: number;
    discovery_stars?: number;
    presentation_stars?: number;
    close_stars?: number;
    feedback_positive?: string | null;
    feedback_improve?: string | null;
    feedback_encourage?: string | null;
    top_moments?: string[] | null;
    transcript?: string | null;
    duration_seconds?: number | null;
  };
};
```

- [ ] **Step 3: Verify build, commit**

```bash
cd roi-plus && npm run build
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/supabase/migrations/00004_roleplay.sql roi-plus/types/database.ts
git commit -m "feat: add roleplay tables with 40 seeded scenarios and TypeScript types"
```

---

### Task 2: Training Data Layer

**Files:**
- Create: `roi-plus/lib/training/queries.ts`
- Create: `roi-plus/lib/training/actions.ts`
- Create: `roi-plus/lib/training/scoring.ts`
- Create: `roi-plus/hooks/use-scenarios.ts`
- Create: `roi-plus/hooks/use-training.ts`

- [ ] **Step 1: Create queries**

Create `roi-plus/lib/training/queries.ts`:

```typescript
import { createClient } from "@/lib/supabase/client";

export async function fetchScenarios(filters?: { type?: string; difficulty?: string; tag?: string }) {
  const supabase = createClient();
  let query = supabase.from("roleplay_scenarios").select("*").order("sort_order", { ascending: true });

  if (filters?.type && filters.type !== "all") query = query.eq("scenario_type", filters.type as any);
  if (filters?.difficulty && filters.difficulty !== "all") query = query.eq("difficulty", filters.difficulty as any);
  if (filters?.tag) query = query.contains("tags", [filters.tag]);

  const { data, error } = await query;
  if (error) throw error;
  return data;
}

export async function fetchScenario(id: string) {
  const supabase = createClient();
  const { data, error } = await supabase.from("roleplay_scenarios").select("*").eq("id", id).single();
  if (error) throw error;
  return data;
}

export async function fetchSessions(userId: string) {
  const supabase = createClient();
  const { data, error } = await supabase.from("roleplay_sessions").select("*").eq("user_id", userId).order("created_at", { ascending: false }).limit(50);
  if (error) throw error;
  return data;
}

export async function fetchSessionsForScenario(scenarioId: string, userId: string) {
  const supabase = createClient();
  const { data, error } = await supabase.from("roleplay_sessions").select("*").eq("scenario_id", scenarioId).eq("user_id", userId).order("created_at", { ascending: false }).limit(10);
  if (error) throw error;
  return data;
}

export async function fetchTrainingStats(userId: string) {
  const supabase = createClient();
  const { data, error } = await supabase.from("roleplay_sessions").select("overall_stars, connection_stars, discovery_stars, presentation_stars, close_stars, scenario_type, created_at").eq("user_id", userId);
  if (error) throw error;

  const sessions = data ?? [];
  const totalSessions = sessions.length;
  if (totalSessions === 0) return { totalSessions: 0, avgStars: 0, avgConnection: 0, avgDiscovery: 0, avgPresentation: 0, avgClose: 0, recentTrend: 0 };

  const avg = (arr: number[]) => arr.length > 0 ? Number((arr.reduce((a, b) => a + b, 0) / arr.length).toFixed(1)) : 0;

  return {
    totalSessions,
    avgStars: avg(sessions.map((s) => s.overall_stars)),
    avgConnection: avg(sessions.map((s) => s.connection_stars)),
    avgDiscovery: avg(sessions.map((s) => s.discovery_stars)),
    avgPresentation: avg(sessions.map((s) => s.presentation_stars)),
    avgClose: avg(sessions.map((s) => s.close_stars)),
    recentTrend: sessions.length >= 5 ? avg(sessions.slice(0, 5).map((s) => s.overall_stars)) - avg(sessions.slice(-5).map((s) => s.overall_stars)) : 0,
  };
}
```

- [ ] **Step 2: Create actions**

Create `roi-plus/lib/training/actions.ts`:

```typescript
import { createClient } from "@/lib/supabase/client";

export async function createSession(input: {
  organization_id: string;
  user_id: string;
  scenario_id: string;
  scenario_title: string;
  scenario_type: string;
  difficulty: string;
  deal_id?: string;
}) {
  const supabase = createClient();
  const { data, error } = await supabase.from("roleplay_sessions").insert(input as any).select().single();
  if (error) throw error;
  return data;
}

export async function saveSessionResults(sessionId: string, results: {
  overall_stars: number;
  connection_stars: number;
  discovery_stars: number;
  presentation_stars: number;
  close_stars: number;
  feedback_positive: string;
  feedback_improve: string;
  feedback_encourage: string;
  top_moments: string[];
  transcript: string;
  duration_seconds: number;
}) {
  const supabase = createClient();
  const { data, error } = await supabase.from("roleplay_sessions").update(results as any).eq("id", sessionId).select().single();
  if (error) throw error;
  return data;
}
```

- [ ] **Step 3: Create scoring module**

Create `roi-plus/lib/training/scoring.ts`:

```typescript
import { generateStructuredResponse } from "@/lib/jarvis/client";

const SCORING_PROMPT = `You are scoring a real estate agent's role-play practice session. The agent practiced a conversation with an AI playing a potential client.

SCORING CATEGORIES (each 1.0 - 5.0, half-star increments):

1. CONNECTION (rapport, empathy, tone, active listening)
2. DISCOVERY (NEPQ-style questions, understanding needs, uncovering motivation)
3. PRESENTATION (value proposition, market knowledge, specificity, confidence)
4. CLOSE (asking for commitment, handling objections, next steps)

FEEDBACK PHILOSOPHY — POSITIVE FIRST:
- "feedback_positive": Lead with 2-3 specific things they did WELL. Quote their exact words. Explain WHY it was effective. Say "you crushed" or "you nailed" — be enthusiastic.
- "feedback_improve": 1-2 refinements framed as UPGRADES, not corrections. Never say "wrong" or "bad." Always say "to go from X to 5 stars, try..." Provide an alternative script they could use.
- "feedback_encourage": End with momentum. Reference improvement. Be encouraging. "Keep going — you're ahead of most agents on this."
- "top_moments": 2-3 exact quotes from the agent that were great.

NEVER say: "You did this wrong" / "You failed" / "Poor" / "You should have" / "That was bad"
ALWAYS say: "Great foundation" / "You nailed" / "To level up" / "Most agents struggle with this — you're ahead"

RESPONSE FORMAT (JSON only):
{
  "overall_stars": 3.5,
  "connection_stars": 4.0,
  "discovery_stars": 3.0,
  "presentation_stars": 4.0,
  "close_stars": 3.0,
  "feedback_positive": "Here's what you crushed...",
  "feedback_improve": "Here's how to level up...",
  "feedback_encourage": "Keep going...",
  "top_moments": ["exact quote 1", "exact quote 2"]
}

Return ONLY valid JSON.`;

interface ScoreResult {
  overall_stars: number;
  connection_stars: number;
  discovery_stars: number;
  presentation_stars: number;
  close_stars: number;
  feedback_positive: string;
  feedback_improve: string;
  feedback_encourage: string;
  top_moments: string[];
}

export async function scoreSession(
  transcript: string,
  scenarioContext: { title: string; description: string; success_criteria: string; focus_areas: string[] }
): Promise<ScoreResult> {
  const userMessage = `SCENARIO: ${scenarioContext.title}
DESCRIPTION: ${scenarioContext.description}
SUCCESS CRITERIA: ${scenarioContext.success_criteria}
FOCUS AREAS: ${scenarioContext.focus_areas.join(", ")}

TRANSCRIPT:
${transcript}`;

  try {
    const { result } = await generateStructuredResponse<ScoreResult>(
      SCORING_PROMPT,
      userMessage,
      { model: "claude-sonnet-4-20250514", maxTokens: 1024 }
    );

    // Clamp stars to valid range
    const clamp = (v: number) => Math.round(Math.min(5, Math.max(1, v)) * 2) / 2;

    return {
      ...result,
      overall_stars: clamp(result.overall_stars),
      connection_stars: clamp(result.connection_stars),
      discovery_stars: clamp(result.discovery_stars),
      presentation_stars: clamp(result.presentation_stars),
      close_stars: clamp(result.close_stars),
    };
  } catch (error) {
    console.error("Scoring failed:", error);
    return {
      overall_stars: 3.0,
      connection_stars: 3.0,
      discovery_stars: 3.0,
      presentation_stars: 3.0,
      close_stars: 3.0,
      feedback_positive: "Great effort on this practice session! The more you practice, the sharper you get.",
      feedback_improve: "Try recording yourself and listening back — you'll catch things you want to adjust.",
      feedback_encourage: "Every session makes you better. Keep showing up!",
      top_moments: [],
    };
  }
}
```

- [ ] **Step 4: Create hooks**

Create `roi-plus/hooks/use-scenarios.ts`:

```typescript
"use client";

import { useQuery } from "@tanstack/react-query";
import { fetchScenarios, fetchScenario, fetchSessionsForScenario } from "@/lib/training/queries";
import { useAuth } from "@/components/providers/auth-provider";

export function useScenarios(filters?: { type?: string; difficulty?: string; tag?: string }) {
  return useQuery({ queryKey: ["scenarios", filters], queryFn: () => fetchScenarios(filters) });
}

export function useScenario(id: string) {
  return useQuery({ queryKey: ["scenario", id], queryFn: () => fetchScenario(id), enabled: !!id });
}

export function useScenarioHistory(scenarioId: string) {
  const { user } = useAuth();
  return useQuery({
    queryKey: ["scenario-history", scenarioId, user?.id],
    queryFn: () => fetchSessionsForScenario(scenarioId, user!.id),
    enabled: !!user && !!scenarioId,
  });
}
```

Create `roi-plus/hooks/use-training.ts`:

```typescript
"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchSessions, fetchTrainingStats } from "@/lib/training/queries";
import { createSession, saveSessionResults } from "@/lib/training/actions";
import { useAuth } from "@/components/providers/auth-provider";
import { useUser } from "@/hooks/use-user";
import { toast } from "sonner";

export function useTrainingSessions() {
  const { user } = useAuth();
  return useQuery({
    queryKey: ["training-sessions", user?.id],
    queryFn: () => fetchSessions(user!.id),
    enabled: !!user,
  });
}

export function useTrainingStats() {
  const { user } = useAuth();
  return useQuery({
    queryKey: ["training-stats", user?.id],
    queryFn: () => fetchTrainingStats(user!.id),
    enabled: !!user,
  });
}

export function useCreateSession() {
  const qc = useQueryClient();
  const { user } = useAuth();
  const { data: profile } = useUser();

  return useMutation({
    mutationFn: (input: { scenario_id: string; scenario_title: string; scenario_type: string; difficulty: string; deal_id?: string }) => {
      if (!user?.id || !profile?.organization_id) throw new Error("Not authenticated");
      return createSession({ organization_id: profile.organization_id, user_id: user.id, ...input });
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["training-sessions"] }),
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useSaveResults() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ sessionId, results }: { sessionId: string; results: Parameters<typeof saveSessionResults>[1] }) =>
      saveSessionResults(sessionId, results),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["training-sessions"] });
      qc.invalidateQueries({ queryKey: ["training-stats"] });
    },
    onError: (e: Error) => toast.error(e.message),
  });
}
```

- [ ] **Step 5: Verify build, commit**

```bash
cd roi-plus && npm run build
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/lib/training/ roi-plus/hooks/use-scenarios.ts roi-plus/hooks/use-training.ts
git commit -m "feat: add training data layer — scenarios, sessions, scoring, and hooks"
```

---

### Task 3: UI Components

**Files:**
- Create: `roi-plus/components/modules/training/star-rating.tsx`
- Create: `roi-plus/components/modules/training/scenario-card.tsx`
- Create: `roi-plus/components/modules/training/scenario-filters.tsx`
- Create: `roi-plus/components/modules/training/scenario-grid.tsx`
- Create: `roi-plus/components/modules/training/category-scores.tsx`
- Create: `roi-plus/components/modules/training/feedback-section.tsx`
- Create: `roi-plus/components/modules/training/score-results.tsx`
- Create: `roi-plus/components/modules/training/roleplay-session.tsx`
- Create: `roi-plus/components/modules/training/session-history.tsx`

This is a large task. The implementer should follow the spec at `docs/superpowers/specs/2026-04-15-roleplay-lab-design.md` and follow existing component patterns from the deals and prospects modules.

Key components:

**`star-rating.tsx`** — Renders 1-5 stars with half-star support. Uses filled/half/empty star icons. Accepts `rating: number` (1.0-5.0) and optional `size: "sm" | "md" | "lg"`.

**`scenario-card.tsx`** — Card showing: title, difficulty badge (Beginner=green, Intermediate=yellow, Advanced=red), type tag, persona name, estimated time, best score (if practiced before). Click → navigates to session page.

**`scenario-filters.tsx`** — Filter chips: type (All/Listing/Buyer/Wholesaling/Prospecting/Difficult) + difficulty (All/Beginner/Intermediate/Advanced).

**`scenario-grid.tsx`** — Uses `useScenarios()` with filters. Shows grid of ScenarioCards. Search bar + filters.

**`category-scores.tsx`** — 4 category rows: label + star rating + score number. Connection, Discovery, Presentation, Close.

**`feedback-section.tsx`** — Three sections with icons: "What you crushed" (green), "Level up" (orange), "Keep going" (blue). Each renders the feedback text.

**`score-results.tsx`** — Full results layout: large overall star rating at top, category scores below, feedback section, top moments (quoted), "Try Again" and "Back to Library" buttons.

**`roleplay-session.tsx`** — Voice session component. Uses ElevenLabs like Jarvis voice, but sends the scenario's `persona_instructions` as context. Has Start/End session buttons, live transcript, timer. On end → sends transcript to scoring API → navigates to results page.

**`session-history.tsx`** — List of past sessions with star rating, scenario name, date. Click → view results.

The implementer should create ALL components, read existing patterns from `roi-plus/components/modules/deals/` and `roi-plus/components/modules/prospects/`, and ensure all components build successfully.

- [ ] **Step 1: Create all 9 component files**

- [ ] **Step 2: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 3: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/components/modules/training/
git commit -m "feat: add training UI components — star rating, scenario cards, results, voice session"
```

---

### Task 4: Pages + Scoring API + Sidebar

**Files:**
- Create: `roi-plus/app/(dashboard)/training/page.tsx`
- Create: `roi-plus/app/(dashboard)/training/session/[scenarioId]/page.tsx`
- Create: `roi-plus/app/(dashboard)/training/results/[sessionId]/page.tsx`
- Create: `roi-plus/app/api/training/score/route.ts`
- Create: `roi-plus/app/api/training/sessions/route.ts`
- Modify: `roi-plus/components/layout/sidebar.tsx` — enable Training nav item

**Training page (`/training`):**
- Header: "Role-Play Lab" + training stats (total sessions, avg stars)
- ScenarioGrid with filters
- Session history section at bottom

**Session page (`/training/session/[scenarioId]`):**
- Fetches scenario data
- Shows scenario brief (title, description, persona, what to aim for)
- "Start Practice" button → RoleplaySession component
- On end → POST transcript to `/api/training/score` → redirect to results

**Results page (`/training/results/[sessionId]`):**
- Fetches session data (with scores and feedback)
- Renders ScoreResults component
- "Try Again" → back to session page
- "Back to Library" → /training

**Scoring API (`/api/training/score`):**
- POST with `{ session_id, transcript, scenario_id, duration_seconds }`
- Fetches scenario for context
- Calls `scoreSession()` from scoring module
- Saves results to session via `saveSessionResults()`
- Returns scored results

**Sessions API (`/api/training/sessions`):**
- GET: list sessions for current user
- POST: create new session

**Sidebar:** Enable Training nav item (`enabled: true`).

- [ ] **Step 1: Create all pages, API routes, and update sidebar**

- [ ] **Step 2: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 3: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/app/\(dashboard\)/training/ roi-plus/app/api/training/ roi-plus/components/layout/sidebar.tsx
git commit -m "feat: add training pages — scenario library, voice session, results, and scoring API"
```

---

### Task 5: Jarvis Training Handlers + Push + Test

**Files:**
- Create: `roi-plus/lib/jarvis/handlers/training-handlers.ts`
- Modify: `roi-plus/lib/jarvis/action-executor.ts`
- Modify: `roi-plus/lib/jarvis/voice-prompts.ts`

- [ ] **Step 1: Create training handlers**

Create `roi-plus/lib/jarvis/handlers/training-handlers.ts`:

```typescript
import type { ActionHandler } from "@/lib/jarvis/action-types";
import { registerAction } from "@/lib/jarvis/action-executor";

const handleStartRoleplay: ActionHandler = async (data, context) => {
  const scenarioType = (data.scenario_type as string) ?? (data.type as string) ?? "";
  const topic = (data.topic as string) ?? "";

  // Search for matching scenario
  const { data: scenarios } = await context.supabase
    .from("roleplay_scenarios")
    .select("id, title, scenario_type, difficulty")
    .order("sort_order", { ascending: true })
    .limit(5);

  let match = scenarios?.find((s) =>
    s.title.toLowerCase().includes(topic.toLowerCase()) ||
    s.scenario_type === scenarioType.toLowerCase()
  );

  if (!match && scenarios && scenarios.length > 0) {
    match = scenarios[0];
  }

  if (match) {
    return {
      success: true,
      message: `Great choice! Head to the Training section to start "${match.title}". It's a ${match.difficulty} level ${match.scenario_type} scenario.`,
      data: { scenario_id: match.id, url: `/training/session/${match.id}` },
    };
  }

  return {
    success: true,
    message: "Head to the Training section to browse all 40 scenarios. You can filter by type — listing, buyer, wholesaling, prospecting, or difficult conversations.",
    data: { url: "/training" },
  };
};

const handleSuggestPractice: ActionHandler = async (data, context) => {
  // Check what the agent is weakest at
  const { data: sessions } = await context.supabase
    .from("roleplay_sessions")
    .select("connection_stars, discovery_stars, presentation_stars, close_stars, scenario_type")
    .eq("user_id", context.userId)
    .order("created_at", { ascending: false })
    .limit(10);

  if (!sessions || sessions.length === 0) {
    return {
      success: true,
      message: "You haven't practiced yet! Start with 'Listing Presentation — Warm Referral' — it's a great beginner scenario to build confidence.",
      data: { url: "/training/session/listing_warm_referral" },
    };
  }

  const avg = (arr: number[]) => arr.reduce((a, b) => a + b, 0) / arr.length;
  const scores = {
    connection: avg(sessions.map((s) => s.connection_stars)),
    discovery: avg(sessions.map((s) => s.discovery_stars)),
    presentation: avg(sessions.map((s) => s.presentation_stars)),
    close: avg(sessions.map((s) => s.close_stars)),
  };

  const weakest = Object.entries(scores).sort((a, b) => a[1] - b[1])[0];
  const suggestions: Record<string, string> = {
    connection: "Try 'Angry Seller' or 'Death in Family' — they'll push your empathy skills.",
    discovery: "Practice 'First-Time Buyer Consultation' or 'Distressed Seller' — great for asking better questions.",
    presentation: "Try 'Commission Objection' or 'FSBO Conversion' — they'll sharpen your value proposition.",
    close: "Practice 'Not Ready Yet' or 'I Need to Think About It' — perfect for closing skills.",
  };

  return {
    success: true,
    message: `Your ${weakest[0]} score is ${weakest[1].toFixed(1)} stars — that's your biggest growth area. ${suggestions[weakest[0]] ?? "Head to the Training section for scenarios."}`,
  };
};

const handleGetTrainingStats: ActionHandler = async (data, context) => {
  const { data: sessions } = await context.supabase
    .from("roleplay_sessions")
    .select("overall_stars, created_at")
    .eq("user_id", context.userId)
    .order("created_at", { ascending: false });

  if (!sessions || sessions.length === 0) {
    return { success: true, message: "No training sessions yet. Head to the Role-Play Lab to start practicing!" };
  }

  const totalSessions = sessions.length;
  const avgStars = (sessions.reduce((sum, s) => sum + s.overall_stars, 0) / totalSessions).toFixed(1);
  const recentAvg = sessions.length >= 5
    ? (sessions.slice(0, 5).reduce((sum, s) => sum + s.overall_stars, 0) / 5).toFixed(1)
    : avgStars;

  return {
    success: true,
    message: `You've completed ${totalSessions} practice sessions with a ${avgStars}-star average. Your last 5 sessions averaged ${recentAvg} stars.${Number(recentAvg) > Number(avgStars) ? " You're trending up!" : ""}`,
  };
};

export function registerTrainingHandlers(): void {
  registerAction("START_ROLEPLAY", handleStartRoleplay);
  registerAction("SUGGEST_PRACTICE", handleSuggestPractice);
  registerAction("GET_TRAINING_STATS", handleGetTrainingStats);
}
```

- [ ] **Step 2: Register handlers and update voice prompt**

Modify `roi-plus/lib/jarvis/action-executor.ts` — add:
```typescript
import { registerTrainingHandlers } from "@/lib/jarvis/handlers/training-handlers";
registerTrainingHandlers();
```

Modify `roi-plus/lib/jarvis/voice-prompts.ts` — add TRAINING section to ACTION_DEFINITIONS:
```
TRAINING:
- START_ROLEPLAY: Start a role-play practice. Optional: scenario_type (listing/buyer/wholesaling/prospecting/difficult), topic (keywords). Suggests a matching scenario.
- SUGGEST_PRACTICE: Get a personalized practice recommendation based on weakest skills.
- GET_TRAINING_STATS: Get training stats (total sessions, average stars, trend).
```

- [ ] **Step 3: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 4: Commit and push**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/lib/jarvis/handlers/training-handlers.ts roi-plus/lib/jarvis/action-executor.ts roi-plus/lib/jarvis/voice-prompts.ts
git commit -m "feat: add 3 Jarvis training actions and update voice prompt"
git push
```

- [ ] **Step 5: User runs migration**

The user must paste `roi-plus/supabase/migrations/00004_roleplay.sql` into Supabase SQL Editor and run it. This creates tables AND seeds all 40 scenarios.

- [ ] **Step 6: Test**

1. Enable Training in sidebar → click it
2. See 40 scenarios in the grid, filter by type/difficulty
3. Pick "Listing Presentation — Warm Referral" → read the brief → Start
4. Have a 3-minute voice conversation with "Linda"
5. End session → see star ratings + positive feedback
6. Test Jarvis: "What should I practice today?" → get personalized suggestion
