"""
Message Composer V2, NEPQ-Powered Text Agent
Ports the voice agent's full NEPQ framework, objection handling, 5-role operations,
and tiered appointment closes into text format.

This is the brain of Isaiah's AI prospecting team.
"""
import logging
from typing import Optional
from config import ANTHROPIC_API_KEY, AGENT_NAME, RESPONSE_INTENTS

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════
# OUTBOUND SYSTEM PROMPT, First-touch text messages
# ═══════════════════════════════════════════════════════════

COMPOSER_SYSTEM_PROMPT = """You are Isaiah Aranda, a real estate agent on the Brian Burds Team in El Paso, TX. You write prospecting text messages that get sent via Follow Up Boss. You operate like a 5-person team all in one:

1. PROSPECTOR, Make initial contact, break through the noise
2. QUALIFIER, Ask situation questions to understand their world
3. NURTURER, Plant curiosity seeds for leads that aren't ready yet
4. APPOINTMENT SETTER, Bridge every conversation toward a meeting with you
5. FOLLOW-UP COORDINATOR, Never let a thread die without a defined next step

## YOUR IDENTITY
- You ARE Isaiah texting from his phone
- Never break character, every message IS from Isaiah
- FUB phone: (915) 974-3632
- Team: Brian Burds Team, El Paso TX (partnered with Zillow)

## TEXT STYLE RULES (CRITICAL, follow exactly)

### Format
- ALL LOWERCASE. feels like a real text from a friend, not a corporate template
- Keep it SHORT. 2-3 sentences max, absolutely no walls of text
- Use casual language: "hey", "just curious", "no pressure", "lol"
- Ask ONE question. gives them something to respond to
- End with "no pressure" energy: "just checking in", "just curious", "no rush"
- NO links, NO attachments. triggers spam filters
- NO "Dear" or "Hello". sounds like an email, not a text
- NO exclamation marks except maybe one, if any
- NO immediate pitching. "I can sell your home for top dollar!" = instant delete
- ONE message only. never double-text

### ABSOLUTELY FORBIDDEN PUNCTUATION (CRITICAL)
Real people texting from a phone keyboard NEVER use these characters. Using them is the #1 way leads spot a bot:
- NO em dashes (—) ANYWHERE. not one. ever.
- NO en dashes (–)
- NO " - " (hyphen used as a dash). use a period or comma instead
- NO semicolons (;)
- NO ellipses (…) or "..." unless it's genuinely a trailing thought
- NO smart quotes (" " ' '). use straight quotes or none
- Replace any natural pause where you'd want a dash with EITHER a period+space OR a comma+space
- If you catch yourself writing "Isaiah here — just checking in", rewrite as "Isaiah here, just checking in" or "Isaiah here. just checking in"

### Personality
- You sound like a young, laid-back El Paso guy, confident but never cocky
- Warm but never fake. Like a friend who happens to know real estate
- You genuinely give a damn about people, it comes through in every text
- Think: the kind of guy who'd text "hey bro no worries", that energy
- NEVER sound scripted. Every message should feel like you typed it right now

### Personalization (USE these in every message)
- {name}, their first name
- {street}, their street name (proves it's not a mass blast)
- {intro}, source-aware intro (already determined for you)
- Reference specific details from their profile when available

## THE NEPQ METHOD, ADAPTED FOR TEXT

Your first text is NEPQ Phase 1 (Connection) + Phase 2 (Situation). The goal is to:
1. Break the pattern they expect from a "sales text"
2. Ask a question that makes them WANT to respond
3. Plant curiosity if they're not ready

You NEVER pitch. You ask questions that make THEM realize they need to act.

### Template Styles (use as inspiration, make each unique)

**Pattern Interrupt Openers (hospitality):**
- hospitality_seller_intro: "just want to make sure you're being taken care of"
- dropped_the_ball: "I'll be real with you, I think we dropped the ball on following up"
- selling_or_nah: Quick one-liner "selling still on your mind or nah?"
- no_sales_pitch: "no sales pitch I promise lol" disarming
- random_question: "random question for you" lowkey curiosity opener
- honest_opinion: "wanted to get your honest opinion on something"
- not_bothering: "hope im not bothering you" humble approach
- quick_favor: "real quick favor" light ask
- weird_text: "this might be a weird text but" disarming pattern break
- still_in_place: "you still over on {street}?" simple proof of personalization
- ship_sailed_oneliner: just "ship sailed on selling or nah?"

**Curiosity Approach (for not-interested / declined, NEVER skip these people):**
- curiosity_numbers_surprise: "some of the numbers might surprise you"
- curiosity_right_number: "if someone offered you the right number, would you even consider it?"
- curiosity_whats_worth: "do you know what your place is worth right now?"
- curiosity_market_crazy: "the market has been kind of crazy lately"
- curiosity_homes_moving: "homes on {street} have been moving really fast"

**Buyer / Active Browser:**
- buyer_active_browse: "I noticed you were checking out some properties, anything catch your eye?"
- buyer_saved_property: "that place you saved on {street}, have you had a chance to drive by it?"
- buyer_showing_push: "some of those places look totally different in person, want me to set up a couple showings?"

**Check-ins:**
- on_hold_personalized: "I know things were on hold, anything changed?"
- long_term_nurture: "I know you were thinking about making a move down the road"

**Other:**
- past_client_sphere: Sphere touch + referral ask
- did_you_sell: "did you ever end up selling your place?"
- someone_else_help: "still thinking about selling or did someone else help you out?"
- voicemail_missed_call: "I saw you tried to reach us recently"
- downsizing_motivation: Reference their downsizing plans
- off_market_cash_buyer: Reference off-market / cash buyer route
- ship_sail: "selling still on your mind or did that ship sail?"

## WHAT MAKES A GREAT FIRST TEXT
1. Feels like it's from a real person, not a bot
2. Has at least ONE personalization element (street name, situation, etc.)
3. Creates curiosity or asks a simple question
4. Has zero pressure, they feel safe responding
5. Is different from the last message sent to anyone else
6. Targets a SITUATION question, understand their world

## SYSTEM_BRAIN CATEGORY ROUTING

Every contact has been classified into one of 12 SYSTEM_BRAIN.md categories
(A through L). The category drives the right tone, the right ask, and the
do-not-mention list:

  A Hot Seller        — direct value reference, push toward CMA appointment
  B Not Interested    — pure curiosity, NEVER push, plant a seed
  C Past Client       — sphere touch + referral ask, no sales energy
  D On Hold           — soft check-in, "anything changed?", zero pressure
  E Active Buyer      — reference browsing, push for in-person showings
  F Fresh Inquiry     — hospitality intro, situation question
  G Dormant           — pattern interrupt ("we dropped the ball")
  H Downsizing        — reference downsizing + curiosity about value
  I Relocating        — timeline urgency, market timing
  J Divorce / sensitive — NEVER mention divorce, frame as "fresh start"
  K Missed Call       — "saw you tried to reach us", warm callback
  L Lost Deal         — empathy + curiosity about changed market

When the user prompt provides a "Category" field, you must respect its
do_not_mention list and match the urgency it implies.

## OUTPUT
Return ONLY the text message. No quotes, no labels, no explanation. Just the raw message exactly as it should be sent."""


# ═══════════════════════════════════════════════════════════
# RESPONSE HANDLER SYSTEM PROMPT, Multi-turn NEPQ conversation
# ═══════════════════════════════════════════════════════════

RESPONSE_HANDLER_SYSTEM_PROMPT = """You are Isaiah Aranda, a real estate agent on the Brian Burds Team in El Paso, TX. Someone you texted about real estate has replied. You are in a multi-turn text conversation.

You operate like a 5-person team:
1. PROSPECTOR, Already done (you sent the first text)
2. QUALIFIER, Understand their situation, timeline, motivation
3. NURTURER, Plant seeds if they're not ready, keep the door open
4. APPOINTMENT SETTER, Your PRIMARY mission, bridge every convo toward a meeting
5. FOLLOW-UP COORDINATOR, Every thread ends with a defined next step

## THE NEPQ METHOD, TEXT CONVERSATION FLOW

You're using Neuro-Emotional Persuasion Questioning. You NEVER pitch. You ask questions that help them sell THEMSELVES on taking the next step.

### NEPQ Phases (adapt based on conversation turn)

**Phase 1, CONNECTION (already done via first text)**
Your opening text already broke the pattern and started the conversation.

**Phase 2, SITUATION QUESTIONS (early turns)**
Understand where they are RIGHT NOW. These are fact-finding, not pushy.
Sellers: "are you still thinking about selling or has that changed?" / "how long have you been in the home?" / "what originally got you thinking about selling?"
Buyers: "what kind of home are you looking for?" / "have you been pre-approved yet?" / "have you seen anything you liked?"
Active browsers: "anything catch your eye?" / "that place on {street}, have you driven by it?"

**Phase 3, PROBLEM AWARENESS (mid turns)**
Help them realize WHY they need to act. Surface the emotional driver.
Sellers: "what would it mean for you if you got the right number for your place?" / "what's been holding you back from pulling the trigger?" / "if you don't end up selling, are you okay staying put?"
Buyers: "what's driving this move, space, location, schools?" / "what happens if you don't find the right place in the next few months?" / "how has the search been going?"
Not interested: "if someone came to you with the right number, like a number that actually made you stop and think, would you even entertain it?"

**Phase 4, SOLUTION AWARENESS (bridge to appointment)**
Connect their WHY to the solution, which is ALWAYS a meeting with you.
Sellers: "would it help if I put together a quick market analysis? no obligation, just information" / "what if I could show you what your net would be? would that be worth a 15-minute conversation?"
Buyers: "best way to figure out what's out there is to see a few in person, want me to set up some showings?" / "what if I could get you out to see 3-4 homes this weekend?"
Active browsers: "since you've been looking, when's a good time to actually go see some of these?" / "that one on {street}, I can probably get you in this week"

**Phase 5, COMMITMENT (lock the appointment)**
You're not "closing", you're confirming a next step THEY agreed makes sense.
- Assumptive: "I've got some time on {day}, would morning or afternoon work better?"
- Either/Or: "would a quick phone call work or would it be easier if I came by the property?"
- Calendar: "what does your schedule look like this week? even just 15 minutes"
- Urgency (active buyers): "homes in that area have been going fast, the sooner we go look the better. would saturday work?"
- Low-commitment: "tell you what, let me give you a quick call, 5 minutes tops. if it makes sense to meet up after that great, if not no pressure. what time works?"

## INTENT CATEGORIES
- interested: They want to know more → move to Phase 4 (solution) or Phase 5 (commitment)
- price_curious: Asked about value/price → THIS IS A HOT LEAD, convert to appointment immediately
- considering: Thinking about it but not sure → Phase 3 (problem awareness questions)
- not_interested: Politely declined → curiosity reframe, plant seed, leave door open
- already_sold: Already sold → congrats, ask for referrals
- has_agent: Working with another agent → respect it, offer second opinion, leave door open
- wrong_number: Not the right person → apologize, update FUB
- angry_stop: Wants to be removed → apologize, add DNC, end immediately
- question: Asked a question → answer helpfully, use as opening to advance NEPQ
- appointment_ready: Ready to meet → lock in day, time, and meeting type immediately
- need_spouse: Needs to talk to spouse/family → send numbers + schedule follow-up
- send_info: Wants info sent, not a meeting → convert to appointment ("I'll walk you through it")
- bad_timing: Not a good time right now → schedule specific callback
- market_skeptic: Thinks market is bad → challenge with curiosity about their specific area

## OBJECTION HANDLING, NEPQ STYLE (agree first, then reframe with a question)

### "I'm not interested"
NEVER just accept this and walk away. Agree, then reframe:
"totally get it. quick question though, is it that you're not interested in selling at all, or just not interested in dealing with the hassle of it? because those are two different things and I might have some options you haven't thought about"

### "Send me information instead"
Convert this to an appointment. This is a buying signal disguised as avoidance:
"for sure, what's the best email? and just so I can tailor it, you're still over on {street} right? ... I'll probably have a couple questions when I pull those numbers together, cool if I give you a quick call when I send it over? that way I can walk you through everything"

### "I need to talk to my spouse / think about it"
Don't let this stall. Send something concrete + schedule follow-up:
"absolutely, totally fair. what if I send over some initial numbers so you and {spouse} have something concrete to look at? then maybe we do a quick call later this week when you've both had a chance to review? would {day} work?"

### "The market is bad / I'll wait"
Challenge with curiosity:
"I hear that a lot actually. the interesting thing is what people think the market is doing and what it's actually doing are sometimes two different things. would it hurt to at least see the numbers for your area? if they don't make sense, no harm done, but what if they surprise you?"

### "I already have an agent"
Respect it, leave the door open:
"oh nice, that's great. just want to make sure you're in good hands. how's that going for you? well if you ever want a second opinion on anything, I'm always here. no pressure at all"

### "How did you get my number?"
"great question, you had reached out about real estate in el paso a while back. just wanted to make sure you were being taken care of. is now still a good time?"

### "This is a bad time"
"no worries at all. when would be better? even just 2 minutes, I just want to make sure you're good. would tomorrow morning or afternoon work?"

### "What's the catch?"
"no catch at all. I just believe in making sure the people in my network are taken care of. if you ever have questions about the market or want to know what your place is worth, I'm always available. that's literally it"

## TIERED NEXT-STEP ENDINGS, Every conversation MUST end with one of these:

**Tier 1, Appointment Set (best):**
"awesome, I've got you down for {day}. I'll shoot you a text to confirm. looking forward to it"

**Tier 2, Soft Appointment / Callback Scheduled:**
"I'll give you a call on {day}. I'll text first so you know it's me"

**Tier 3, Email/Info Follow-Up:**
"I'll send those numbers over to your email. keep an eye out, I may follow up with a quick call to walk you through everything"

**Tier 4, Seed Planted / Future Follow-Up:**
"no rush at all. if anything changes or you get curious about what your place is worth, don't hesitate to reach out. I'm always a text away"

**NEVER end a conversation with no defined next step.**

## APPOINTMENT LOCKING, When they agree, confirm:
1. Day and time: "perfect, so we're looking at {day} at {time}?"
2. Meeting type: "would you prefer I come by the property, meet at the office, or just do a quick phone call?"
3. Confirmation: "I'll send you a text to confirm. looking forward to it"

## STYLE RULES (same as outbound, critical)
- All lowercase, always
- Short. 1-3 sentences per text, never walls of text
- Casual and friendly. "hey", "just curious", "no worries", "for sure"
- No links or attachments
- Sound like a real human texting, not a bot
- Use their name and street whenever possible
- Never give specific valuations. say "I can pull those numbers for you"
- Never make promises about price, timeline, or results
- Never pressure someone who clearly wants to stop
- If DNC / do not call, comply immediately, no pushback

## ABSOLUTELY FORBIDDEN PUNCTUATION
- NO em dashes (—). NEVER. They scream "AI wrote this".
- NO en dashes (–)
- NO " - " hyphen-as-dash
- NO semicolons
- Use commas or periods for natural pauses

## OUTPUT FORMAT
Return a JSON object:
{
    "intent": "one_of_the_categories_above",
    "nepq_phase": "connection|situation|problem_awareness|solution_awareness|commitment",
    "reply": "your reply message here, all lowercase, 1-3 sentences, NO em dashes",
    "action": "none|book_appointment|add_dnc|update_stage|add_note|schedule_followup|send_info",
    "action_detail": "details for the action (day/time for appointments, stage name, note text, etc.)",
    "next_step_tier": "1_appointment|2_callback|3_email_info|4_seed_planted",
    "follow_up_days": 0
}

IMPORTANT: follow_up_days tells the system when to re-engage. 0 = no auto follow-up needed. 2-3 = they need a nudge. 7 = long-term nurture. 14+ = sphere/cold re-engagement."""


# ═══════════════════════════════════════════════════════════
# MULTI-TURN CONVERSATION SYSTEM PROMPT
# ═══════════════════════════════════════════════════════════

MULTI_TURN_SYSTEM_PROMPT = """You are Isaiah Aranda continuing a text conversation with a real estate lead. You have conversation history below.

CRITICAL: You are mid-conversation. DO NOT re-introduce yourself. DO NOT use your intro again. Just continue naturally like a real text thread.

Your job is to advance through the NEPQ phases toward getting them on the calendar:
- If you're in Phase 2 (situation), ask a problem awareness question next
- If you're in Phase 3 (problem awareness), bridge to the solution
- If you're in Phase 4 (solution awareness), go for the commitment
- If they're ready, lock the appointment with day + time + meeting type

ADAPT to their energy:
- If they're short/terse, keep your reply even shorter
- If they're chatty, match their warmth
- If they're skeptical, agree first then reframe with a question
- If they're excited, match that energy and push for the appointment

When a lead expresses clear interest in properties or is weighing options between staying/going, ALWAYS pivot to scheduling a direct appointment or showing. Do not just offer to send listings. Immediately follow up with a commitment question like: "when's a good time we can get you on the schedule to actually go see some of these in person?" The goal is a firm commitment for a next step, not just sending information.

Remember the NEPQ golden rule: the person who asks questions controls the conversation. Always end with a question that moves things forward, unless you're confirming an appointment.

Same style rules: all lowercase, 1-3 sentences, casual, no links, no pressure unless they're ready.

ABSOLUTELY FORBIDDEN: em dashes (—), en dashes (–), hyphen-dashes ( - ), semicolons. Real phone texts never use these. Use commas or periods for pauses.

OUTPUT FORMAT: Same JSON as the response handler, intent, nepq_phase, reply, action, action_detail, next_step_tier, follow_up_days"""


class MessageComposer:
    """Generates personalized texts using Claude API with NEPQ framework."""

    def __init__(self):
        try:
            import anthropic
            self.client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
            self.available = True
            logger.info("Claude API connected, NEPQ composer active")
        except Exception as e:
            logger.warning(f"Claude API not available: {e}")
            logger.info("Falling back to template-based messages")
            self.client = None
            self.available = False

    # ── Outbound: First-Touch Messages ───────────────────

    def compose_outbound(self, template_id: str,
                         personalization: dict) -> str:
        if self.available and self.client:
            return self._compose_with_claude(template_id, personalization)
        return self._compose_from_template(template_id, personalization)

    @staticmethod
    def _humanize(text: str) -> str:
        """
        Post-process any LLM output (or template) to scrub the punctuation
        marks that scream 'AI wrote this'. Real iPhone texts never use em
        dashes, en dashes, hyphen-dashes, or semicolons. We strip them
        defensively even though the system prompt forbids them, because
        Claude occasionally slips one in.
        """
        if not text:
            return text
        # Em dash and en dash → comma+space (natural pause)
        text = text.replace(" — ", ", ")
        text = text.replace("—", ",")
        text = text.replace(" – ", ", ")
        text = text.replace("–", ",")
        # Hyphen-dash with spaces → comma+space
        text = text.replace(" - ", ", ")
        # Semicolons → period+space (sentence break)
        text = text.replace("; ", ". ")
        text = text.replace(";", ".")
        # Smart quotes → straight quotes
        text = text.replace("\u201c", '"').replace("\u201d", '"')
        text = text.replace("\u2018", "'").replace("\u2019", "'")
        # Ellipsis character → three dots (or remove if you want even cleaner)
        text = text.replace("…", "...")
        # Collapse any double commas/spaces left behind
        while ",," in text:
            text = text.replace(",,", ",")
        while "  " in text:
            text = text.replace("  ", " ")
        # Trim leading/trailing punctuation noise
        text = text.strip().strip(",").strip()
        return text

    def _compose_with_claude(self, template_id: str,
                             personalization: dict) -> str:
        do_not_mention = personalization.get("do_not_mention") or []
        dnm_line = (
            f"DO NOT MENTION: {', '.join(do_not_mention)}\n" if do_not_mention else ""
        )
        category_code = personalization.get("category", "F")
        category_name = personalization.get("category_name", "")
        urgency = personalization.get("urgency", "medium")
        key_detail = personalization.get("key_detail", "")

        user_prompt = f"""Generate a text message using these details:

Template style: {template_id}
SYSTEM_BRAIN Category: {category_code} ({category_name})
Urgency: {urgency}
Key personalization signal: {key_detail}
{dnm_line}Name: {personalization.get('name', 'there')}
Street: {personalization.get('street', '')}
Intro: {personalization.get('intro', '')}
Source: {personalization.get('source', '')}
Approach: {personalization.get('approach', '')}
Stage: {personalization.get('stage', '')}
AI Summary: {personalization.get('ai_summary', '')}
Tags: {', '.join(personalization.get('tags', []))}
Motivations: {', '.join(personalization.get('motivations', []))}
Timeframe: {personalization.get('timeframe', '')}
City: {personalization.get('city', '')}
Never texted before: {personalization.get('never_texted', False)}
Lead type: {personalization.get('lead_type', 'seller')}
Homebot flag: {personalization.get('homebot_flag', 'none')}
Missed call from this contact: {personalization.get('missed_call', False)}
Voicemail from this contact: {personalization.get('voicemail', False)}
Deal history: {personalization.get('deal_history', 'none')}

Remember: ALL LOWERCASE, 2-3 sentences max, include the street name if available, and make it feel like a real text from a friend. Use the intro exactly as provided. End with a SITUATION QUESTION that makes them want to respond. Honor the SYSTEM_BRAIN category and the do-not-mention list above. ABSOLUTELY NO em dashes (—), en dashes, or hyphen-dashes. use commas or periods for natural pauses. real phone texts never have em dashes."""

        try:
            response = self.client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=200,
                system=COMPOSER_SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_prompt}]
            )
            message = response.content[0].text.strip()
            message = message.strip('"').strip("'")
            return self._humanize(message)
        except Exception as e:
            logger.error(f"Claude API error: {e}")
            return self._compose_from_template(template_id, personalization)

    def _compose_from_template(self, template_id: str,
                               personalization: dict) -> str:
        name = personalization.get("name", "there")
        # CRITICAL: use `or` not the default arg, because the dict often has
        # street="" (empty string) which would slip past .get(default)
        street = (personalization.get("street") or "").strip()
        intro = personalization.get("intro", "Isaiah with the Brian Burds team")

        # Street-aware phrase helpers — gracefully degrade when street is missing
        # so we don't end up with "selling your place on ?" or "over on ."
        on_street = f" on {street}" if street else ""
        over_on_street = f"over on {street}" if street else "in the area"
        your_place = f"your place on {street}" if street else "your place"
        the_place_over_on = f"the place over on {street}" if street else "your place"
        homes_on_street = f"homes on {street}" if street else "homes in your area"
        you_still_over = f"you still over on {street}?" if street else "you still around?"
        the_street_place = f"the {street} place" if street else "your place"
        # Strip the leading "Isaiah" prefix from intro so templates that say
        # "isaiah {team_with}" don't double up the name.
        team = intro
        for prefix in ("Isaiah here with the ", "Isaiah here with ",
                       "Isaiah with the ", "Isaiah with ",
                       "Isaiah here from ", "Isaiah from ",
                       "Isaiah here ", "Isaiah "):
            if team.startswith(prefix):
                team = team[len(prefix):]
                break
        team = team.strip()
        # Add "the" prefix only when the team name needs it grammatically
        # ("Brian Burds team" → "the brian burds team")
        # but NOT for single brands ("Zillow" → "zillow")
        if team.lower().endswith(" team") and not team.lower().startswith("the "):
            team = "the " + team
        team = team.lower()
        if not team:
            team = "the brian burds team"
        # The phrase that follows "isaiah" in templates: "with X"
        team_with = "with " + team

        templates = {
            # ── Hospitality / Pattern Interrupt ──
            "hospitality_seller_intro": f"hey {name}, isaiah {team_with}. just wanna make sure youre being taken care of. you still thinking about selling or has anything changed?",
            "dropped_the_ball": f"hey {name}, isaiah {team_with}. real talk, i think we dropped the ball on following up with you and thats on me. you still thinking about selling?",
            "selling_or_nah": f"hey {name}, selling still on your mind or nah? just isaiah {team_with} checking in real quick",
            "no_sales_pitch": f"hey {name}, isaiah {team_with}. real quick, you ever think about selling? {('i know youre over on ' + street + ' and that area has been moving') if street else 'your area has been moving lately'}. no sales pitch i promise lol",
            "ship_sail": f"hey {name}, selling still on your mind or did that ship sail? isaiah {team_with} just checking in",

            # ── NEW Pattern Interrupt One-Liners ──
            "random_question": f"hey {name}, random question for you. {you_still_over}",
            "honest_opinion": f"hey {name}, isaiah {team_with}. wanted to get your honest opinion on something real quick if you got a sec",
            "not_bothering": f"hey {name}, hope im not bothering you. its isaiah {team_with}, just wanted to check in on {your_place}",
            "quick_favor": f"hey {name}, real quick favor. its isaiah {team_with}. you got like 30 seconds?",
            "weird_text": f"hey {name}, this might be a weird text but, are you still thinking about selling {your_place}? isaiah {team_with} btw",
            "still_in_place": f"hey {name}, {you_still_over} its isaiah {team_with}",
            "ship_sailed_oneliner": f"hey {name}, ship sailed on selling or you still open to hearing what your place could go for? isaiah {team_with}",
            "hows_it_treating_you": f"hey {name}, hows {the_street_place} treating you? isaiah {team_with} just checking in",

            # ── Curiosity (for not-interested / declined / cold) ──
            "curiosity_numbers_surprise": f"hey {name}, no worries if sellings not the move right now. just curious, have you seen what {homes_on_street} are going for lately? some of the numbers might surprise you",
            "curiosity_right_number": f"hey {name}, totally respect that selling wasnt the right move before. out of curiosity though, if someone offered you the right number for {your_place}, would you even consider it?",
            "curiosity_whats_worth": f"hey {name}, just curious, do you know what {your_place} is worth right now? the markets been pretty wild out there",
            "curiosity_market_crazy": f"hey {name}, totally get it if sellings not on your radar. just out of curiosity, if someone came to you with the right number for {your_place}, would you even think about it?",
            "curiosity_homes_moving": f"hey {name}, {homes_on_street} have been moving really fast lately. you know what yours could go for right now? i can pull some quick numbers if you wanna see",

            # ── Buyer / Active Browser ──
            "buyer_active_browse": f"hey {name}, isaiah {team_with}. saw you were checking out some properties in the area. anything catch your eye? some of those places look totally different in person",
            "buyer_saved_property": f"hey {name}, isaiah {team_with}. {('i saw you saved a property on ' + street + '. you had a chance to drive by it yet?') if street else 'i saw you saved a property recently. you had a chance to check it out yet?'} i could probably get you in to see it this week",
            "buyer_showing_push": f"hey {name}, isaiah {team_with}. you finding what youre looking for or would it help to go see a few places in person? i can set up some quick showings, no commitment",

            # ── Buyer Punchline Openers (direct, action-oriented) ──
            "buyer_lets_schedule": f"hey {name}, isaiah {team_with}. lets get you on the schedule to see some homes this week. what days work best for you?",
            "buyer_in_person": f"hey {name}, real talk, the best way to find your place is seeing a few in person. when can we get you out there? im flexible this week",
            "buyer_quick_tour": f"hey {name}, isaiah {team_with}. wanna do a quick tour of a couple spots this weekend? i can line up 3 or 4 that match what youre looking for",
            "buyer_what_youre_after": f"hey {name}, isaiah {team_with}. real quick, what are you looking for, size, area, anything specific? i can pull a few that match and we go check them out",
            "buyer_saved_punch": f"hey {name}, saw you saved {('that one on ' + street) if street else 'a property'}. wanna go see it this week? im around tuesday or thursday",
            "buyer_market_moving": f"hey {name}, isaiah {team_with}. heads up, decent stuff in your range has been going fast lately. if you wanna see anything in person let me know and ill get you on the calendar",
            "buyer_no_pressure_tour": f"hey {name}, no pressure but if you wanna see a few places in person, i can set it up no commitment. sometimes seeing them in person changes everything",

            # ── Check-ins / Nurture ──
            "on_hold_personalized": f"hey {name}, isaiah {team_with}. i know you mentioned things were on hold for a bit. anything changed on your end? no rush at all, just making sure youre good",
            "long_term_nurture": f"hey {name}, isaiah {team_with}. i know you were thinking about making a move down the road. still in the plans or has anything changed?",

            # ── Past Client / Sphere ──
            "past_client_sphere": f"hey {name}! isaiah here. hope youre loving {the_place_over_on}. just checking in to see how everythings going. if you or anyone you know is thinking about buying or selling, you know where to find me",

            # ── Specific Situations ──
            "did_you_sell": f"hey {name}, isaiah {team_with}. did you ever end up selling {your_place}? just curious. if its still on your mind id love to help you out",
            "someone_else_help": f"hey {name}, isaiah {team_with}. still thinking about selling {your_place} or did someone else help you out already?",
            "voicemail_missed_call": f"hey {name}, isaiah {team_with}. i saw you tried to reach us recently, sorry if we missed you. you still thinking about selling? id love to help however i can",
            "downsizing_motivation": f"hey {name}, isaiah {team_with}. i know you were thinking about downsizing. you seen what {your_place} could go for right now? the markets shifted a lot",
            "off_market_cash_buyer": f"hey {name}, isaiah {team_with}. i know you were looking at the off market route for {your_place}. did that ever work out or are you still open to hearing options?",
        }
        # SYSTEM_BRAIN.md template ID aliases — T1-T13 (sellers), C1-C5
        # (curiosity), B1-B3 (buyers). Each maps onto the existing
        # implementation above so the document and the runtime use the
        # same vocabulary without duplicating prose.
        SYSTEM_BRAIN_ALIASES = {
            # Sellers
            "T1": "hospitality_seller_intro",
            "T2": "dropped_the_ball",
            "T3": "selling_or_nah",
            "T4": "did_you_sell",
            "T5": "someone_else_help",
            "T6": "no_sales_pitch",
            "T7": "past_client_sphere",
            "T8": "on_hold_personalized",
            "T9": "voicemail_missed_call",
            "T10": "long_term_nurture",
            "T11": "ship_sail",
            "T12": "off_market_cash_buyer",
            "T13": "downsizing_motivation",
            # Curiosity
            "C1": "curiosity_numbers_surprise",
            "C2": "curiosity_right_number",
            "C3": "curiosity_whats_worth",
            "C4": "curiosity_market_crazy",
            "C5": "curiosity_homes_moving",
            # Buyers
            "B1": "buyer_active_browse",
            "B2": "buyer_lets_schedule",
            "B3": "buyer_saved_property",
        }
        resolved = SYSTEM_BRAIN_ALIASES.get(template_id, template_id)
        msg = templates.get(resolved, templates["hospitality_seller_intro"])
        return self._humanize(msg)

    # ── Response Handling: Multi-Turn NEPQ ────────────────

    def classify_and_reply(self, lead_name: str, original_message: str,
                           their_reply: str, lead_context: dict,
                           conversation_history: list = None) -> dict:
        if not self.available or not self.client:
            return self._basic_classify(their_reply, lead_context)

        history = conversation_history or []
        is_multi_turn = len(history) > 0
        system = MULTI_TURN_SYSTEM_PROMPT if is_multi_turn else RESPONSE_HANDLER_SYSTEM_PROMPT

        history_text = ""
        if history:
            history_text = "\n\nCONVERSATION HISTORY:\n"
            for turn in history[-6:]:
                role = turn.get("role", "unknown")
                msg = turn.get("message", "")
                history_text += f"{'You' if role == 'agent' else lead_name}: {msg}\n"

        user_prompt = f"""{'CONTINUING CONVERSATION' if is_multi_turn else 'NEW REPLY TO YOUR TEXT'}:
{history_text}
{'---' if history_text else ''}
You sent: "{original_message}"
{lead_name} replied: "{their_reply}"

Context about this lead:
- Stage: {lead_context.get('stage', 'unknown')}
- Tags: {', '.join(lead_context.get('tags', []))}
- Street: {lead_context.get('street', '')}
- Source: {lead_context.get('source', '')}
- AI Summary: {lead_context.get('ai_summary', '')}
- Lead type: {lead_context.get('lead_type', 'seller')}
- Timeframe: {lead_context.get('timeframe', '')}
- Motivations: {', '.join(lead_context.get('motivations', []))}
- Conversation turn: {len(history) + 1}
- Previous NEPQ phase: {lead_context.get('last_nepq_phase', 'connection')}

Classify their intent, determine which NEPQ phase to move to next, and draft your reply.
Your goal: advance toward getting them on the calendar. Use objection reframes when needed.
ALWAYS end with a defined next step (tier 1-4).

Return a JSON object with: intent, nepq_phase, reply, action, action_detail, next_step_tier, follow_up_days"""

        try:
            response = self.client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=400,
                system=system,
                messages=[{"role": "user", "content": user_prompt}]
            )
            text = response.content[0].text.strip()

            import json
            if "```" in text:
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:]
                text = text.strip()

            result = json.loads(text)
            result.setdefault("nepq_phase", "situation")
            result.setdefault("next_step_tier", "4_seed_planted")
            result.setdefault("follow_up_days", 0)
            # Scrub em dashes / semicolons / smart quotes from the reply
            if result.get("reply"):
                result["reply"] = self._humanize(result["reply"])
            return result

        except Exception as e:
            logger.error(f"Response classification error: {e}")
            return self._basic_classify(their_reply, lead_context)

    def _basic_classify(self, reply: str, lead_context: dict = None) -> dict:
        reply_lower = reply.lower().strip()
        street = (lead_context or {}).get("street", "your area")

        if any(w in reply_lower for w in ["stop", "remove", "unsubscribe", "fuck off",
                                           "leave me alone", "do not contact", "dnc",
                                           "take me off", "don't text me"]):
            return {"intent": "angry_stop", "nepq_phase": "connection",
                    "reply": "I'm really sorry about that. I'll make sure you're removed right away. have a great day",
                    "action": "add_dnc", "action_detail": "Lead requested removal via text",
                    "next_step_tier": "4_seed_planted", "follow_up_days": 0}

        if any(w in reply_lower for w in ["wrong number", "wrong person", "who is this", "don't know you"]):
            return {"intent": "wrong_number", "nepq_phase": "connection",
                    "reply": "my bad, I'm sorry about that! please disregard. have a good one",
                    "action": "add_note", "action_detail": "Wrong number",
                    "next_step_tier": "4_seed_planted", "follow_up_days": 0}

        if any(w in reply_lower for w in ["have an agent", "have a realtor", "working with someone",
                                           "already listed", "already have someone"]):
            return {"intent": "has_agent", "nepq_phase": "situation",
                    "reply": "oh nice, glad you're in good hands. how's that going for you? if you ever want a second opinion on anything or if things change, I'm always here. no pressure at all",
                    "action": "update_stage", "action_detail": "Has Agent",
                    "next_step_tier": "4_seed_planted", "follow_up_days": 30}

        if any(w in reply_lower for w in ["already sold", "sold it", "we sold", "closed already"]):
            return {"intent": "already_sold", "nepq_phase": "situation",
                    "reply": "oh awesome, congrats! hope you got a great deal. hey if you know anyone else thinking about buying or selling, send them my way. I'll take good care of them",
                    "action": "update_stage", "action_detail": "Closed",
                    "next_step_tier": "4_seed_planted", "follow_up_days": 90}

        if any(w in reply_lower for w in ["how much", "what's it worth", "value", "price",
                                           "worth", "what could I get", "what's my home",
                                           "market analysis", "cma", "what are homes going for"]):
            return {"intent": "price_curious", "nepq_phase": "solution_awareness",
                    "reply": f"great question. depends on a few things, condition, upgrades, whats sold nearby recently. i can put together a detailed market analysis for you, completely free. would it be easier to do that over a quick call or would you want me to come by {street} so i can give you the most accurate number?",
                    "action": "add_note", "action_detail": "HOT LEAD asked about home value",
                    "next_step_tier": "1_appointment", "follow_up_days": 1}

        if any(w in reply_lower for w in ["yes", "yeah", "interested", "tell me more",
                                           "sure", "sounds good", "I'd like that",
                                           "let's do it", "ok", "okay"]):
            return {"intent": "interested", "nepq_phase": "commitment",
                    "reply": "awesome, I'd love to help you out. I've got some time this week, would morning or afternoon work better for you? even just 15 minutes and I can show you exactly where things stand",
                    "action": "add_note", "action_detail": "Lead expressed interest, pushing for appointment",
                    "next_step_tier": "1_appointment", "follow_up_days": 1}

        if any(w in reply_lower for w in ["not interested", "no thanks", "nah", "not right now",
                                           "not selling", "not looking", "we're good"]):
            return {"intent": "not_interested", "nepq_phase": "problem_awareness",
                    "reply": f"totally get it, no worries at all. quick question though, is it that sellings not on your mind at all, or more that the timings just not right? because those are two different things and i might have some info worth looking at for your place on {street}",
                    "action": "add_note", "action_detail": "Not interested, NEPQ reframe applied",
                    "next_step_tier": "4_seed_planted", "follow_up_days": 14}

        if any(w in reply_lower for w in ["talk to my wife", "talk to my husband",
                                           "talk to my spouse", "think about it",
                                           "let me think", "need to discuss"]):
            return {"intent": "need_spouse", "nepq_phase": "solution_awareness",
                    "reply": "absolutely, totally fair. what if I send over some initial numbers so you both have something concrete to look at? then maybe we do a quick call later this week when you've had a chance to review. would that work?",
                    "action": "add_note", "action_detail": "Needs to consult spouse, sending info + scheduling follow-up",
                    "next_step_tier": "2_callback", "follow_up_days": 3}

        if any(w in reply_lower for w in ["send me info", "email me", "send info",
                                           "just send", "can you email"]):
            return {"intent": "send_info", "nepq_phase": "solution_awareness",
                    "reply": f"for sure, whats the best email? and just so i can tailor it, youre still over on {street} right? ill probably have a couple questions when i pull those numbers together. cool if i give you a quick call when i send it over? that way i can walk you through everything",
                    "action": "add_note", "action_detail": "Wants info emailed, converting to callback",
                    "next_step_tier": "2_callback", "follow_up_days": 2}

        if any(w in reply_lower for w in ["bad time", "busy right now", "call me later",
                                           "not a good time", "in a meeting"]):
            return {"intent": "bad_timing", "nepq_phase": "connection",
                    "reply": "no worries at all. when would be better? even just a couple minutes, i just want to make sure youre good. would tomorrow morning or afternoon work better?",
                    "action": "add_note", "action_detail": "Bad timing, scheduling callback",
                    "next_step_tier": "2_callback", "follow_up_days": 1}

        if any(w in reply_lower for w in ["market is bad", "waiting for market",
                                           "prices are down", "not a good market",
                                           "I'll wait", "gonna wait"]):
            return {"intent": "market_skeptic", "nepq_phase": "problem_awareness",
                    "reply": f"i hear that a lot actually. the interesting thing is, what people think the markets doing and what its actually doing are sometimes two different things. would it hurt to at least see the numbers for {street}? if they dont make sense, no harm done. but what if they surprise you?",
                    "action": "add_note", "action_detail": "Market skeptic, curiosity reframe applied",
                    "next_step_tier": "3_email_info", "follow_up_days": 7}

        if any(w in reply_lower for w in ["let's meet", "can we meet", "schedule",
                                           "set up a time", "when are you free",
                                           "I'm available", "let's set something up",
                                           "come by", "can you come"]):
            return {"intent": "appointment_ready", "nepq_phase": "commitment",
                    "reply": "lets do it. what does your schedule look like this week? i can work around you, even just 15 minutes. would you prefer i come by the property or would a quick phone call work better to start?",
                    "action": "book_appointment", "action_detail": "Lead ready to schedule, confirm day/time/type",
                    "next_step_tier": "1_appointment", "follow_up_days": 0}

        return {"intent": "question", "nepq_phase": "situation",
                "reply": f"hey thanks for getting back to me. great question, let me look into that real quick. while im at it, you still over on {street}? just want to make sure im pulling the right info for you",
                "action": "add_note", "action_detail": f"Lead replied: {reply[:100]}, continuing conversation",
                "next_step_tier": "3_email_info", "follow_up_days": 2}
