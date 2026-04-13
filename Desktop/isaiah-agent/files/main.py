"""
Isaiah AI Prospecting Agent — Main Entry Point
Runs the full prospecting loop: pull leads → decide → compose → send → handle replies
"""
import asyncio
import time
import random
import logging
import signal
import sys
from datetime import datetime
from pathlib import Path
from pytz import timezone

from config import (
    TIMEZONE, TEXTING_START_HOUR, TEXTING_END_HOUR,
    DAILY_TEXT_LIMIT, MIN_SECONDS_BETWEEN_TEXTS, MAX_SECONDS_BETWEEN_TEXTS,
    PRIORITY_LISTS, VOICE_DAILY_CALL_LIMIT, VOICE_DRAIN_INTERVAL_SECONDS,
    AGENT_MODE, FETCH_LIMIT_PER_LIST, TONE_OVERRIDE, REPLY_MONITOR,
    TARGET_LIST_OVERRIDE,
)
from fub_api import FUBClient
from decision_engine import DecisionEngine
from message_composer import MessageComposer
from browser_agent import BrowserAgent
from response_handler import ResponseHandler
from reply_monitor import ReplyMonitor
from voice_agent import VoiceAgent, VoiceAgentError
import activity_logger as activity
from models import DailyStats

# ── Logging Setup ────────────────────────────────────────
Path("logs").mkdir(exist_ok=True)
# Reconfigure stdout to UTF-8 so unicode chars (✓, 📞, ⚠️) don't crash on Windows cp1252
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(
            f"logs/agent_{datetime.now().strftime('%Y%m%d')}.log",
            encoding="utf-8",
        ),
    ]
)
logger = logging.getLogger("main")

# ── Timezone ─────────────────────────────────────────────
MST = timezone(TIMEZONE)


class ProspectingAgent:
    """The main agent that orchestrates everything."""

    def __init__(self):
        self.fub = FUBClient()
        self.engine = DecisionEngine(fub=self.fub)
        self.composer = MessageComposer()
        self.browser = BrowserAgent()
        self.response_handler = ResponseHandler(self.fub, self.composer, self.engine)
        self.stats = DailyStats(date=datetime.now(MST).strftime("%Y-%m-%d"))
        self._send_fail_counts: dict[int, int] = {}  # person_id -> consecutive failures
        self.running = True

        # Voice agent — skip entirely in text_only mode
        if AGENT_MODE == "text_only":
            logger.info("Voice agent skipped (mode=text_only)")
            self.voice = None
        else:
            try:
                self.voice = VoiceAgent()
                logger.info("✓ Voice agent (ElevenLabs) initialized")
            except VoiceAgentError as e:
                logger.warning(f"Voice agent disabled: {e}")
                self.voice = None

        # Reply monitor — detects and responds to incoming texts
        self.reply_monitor = ReplyMonitor(
            fub=self.fub,
            browser=self.browser,
            composer=self.composer,
            engine=self.engine,
            response_handler=self.response_handler,
        )

        # conversation_id → lead_id, awaiting transcript ingestion
        self.pending_voice_calls: dict[str, int] = {}
        self._last_voice_drain = 0.0

    async def start(self):
        """Boot up the agent."""
        logger.info("=" * 60)
        logger.info("  ISAIAH PROSPECTING AGENT — STARTING UP")
        logger.info(f"  MODE: {AGENT_MODE.upper()}")
        if TONE_OVERRIDE != "default":
            logger.info(f"  TONE: {TONE_OVERRIDE.upper()}")
        logger.info(f"  REPLY MONITOR: {'ON' if REPLY_MONITOR else 'OFF'}")
        logger.info("=" * 60)

        # Test FUB API connection
        logger.info("Testing FUB API connection...")
        me = self.fub.get_me()
        if me:
            logger.info(f"✓ Connected to FUB as: {me.get('name', 'Unknown')}")
        else:
            logger.error("✗ FUB API connection failed — check your API key")
            return

        # Start browser — skip if call-only mode or text limit is 0
        if AGENT_MODE == "call_only" or DAILY_TEXT_LIMIT == 0:
            logger.info(f"Browser skipped (mode={AGENT_MODE}, text_limit={DAILY_TEXT_LIMIT})")
            self.browser = None
        else:
            logger.info("Starting browser agent...")
            await self.browser.start()
            if not self.browser.logged_in:
                logger.error("✗ Browser login failed — check your credentials")
                return
            logger.info("✓ Browser logged into FUB")

        # Main loop
        logger.info("Agent is LIVE — starting prospecting loop")
        await self.run_loop()

    async def run_loop(self):
        """Main loop — runs continuously during texting hours."""
        while self.running:
            try:
                now = datetime.now(MST)
                hour = now.hour

                # Check if we're in texting hours
                if hour < TEXTING_START_HOUR or hour >= TEXTING_END_HOUR:
                    next_start = now.replace(
                        hour=TEXTING_START_HOUR, minute=0, second=0
                    )
                    if hour >= TEXTING_END_HOUR:
                        from datetime import timedelta
                        next_start += timedelta(days=1)

                    wait_seconds = (next_start - now).total_seconds()
                    logger.info(f"Outside texting hours ({TEXTING_START_HOUR}AM-{TEXTING_END_HOUR}PM MST)")
                    logger.info(f"Next session starts at {next_start.strftime('%I:%M %p MST')}")
                    logger.info(f"Sleeping for {wait_seconds/3600:.1f} hours...")

                    # Reset daily stats at midnight
                    if hour >= TEXTING_END_HOUR:
                        self.engine.reset_daily()
                        self.stats = DailyStats(date=now.strftime("%Y-%m-%d"))

                    await asyncio.sleep(min(wait_seconds, 3600))
                    continue

                # Check daily budget — only switch to monitoring mode if BOTH
                # text and voice are exhausted (or voice is disabled)
                text_exhausted = self.engine.texts_sent_today >= DAILY_TEXT_LIMIT
                voice_exhausted = (
                    not self.voice
                    or self.engine.voice_calls_today >= VOICE_DAILY_CALL_LIMIT
                )
                if text_exhausted and voice_exhausted:
                    logger.info(
                        f"Daily limits reached "
                        f"(texts: {self.engine.texts_sent_today}/{DAILY_TEXT_LIMIT}, "
                        f"voice: {self.engine.voice_calls_today}/{VOICE_DAILY_CALL_LIMIT})"
                    )
                    logger.info("Switching to response monitoring mode...")
                    if REPLY_MONITOR:
                        await self.reply_monitor.check_and_respond()
                    if self.voice:
                        await self._drain_voice_results()
                    await asyncio.sleep(300)  # check every 5 minutes
                    continue

                # Get current time block and matching lists
                current_block = self.engine.get_current_time_block()
                active_lists = self.engine.get_lists_for_current_block()

                if not active_lists:
                    # If no specific block, work through all lists
                    active_lists = PRIORITY_LISTS

                # Run prospecting cycle
                await self._prospect_cycle(active_lists)

                # Check for replies between batches
                if REPLY_MONITOR:
                    await self.reply_monitor.check_and_respond()

                # Voice fallback for non-responders + drain finished calls
                if self.voice:
                    await self._voice_fallback_pass()
                    await self._drain_voice_results()

                # Human-like pause between batches
                pause = random.randint(
                    MIN_SECONDS_BETWEEN_TEXTS,
                    MAX_SECONDS_BETWEEN_TEXTS
                )
                logger.info(f"Pausing {pause}s before next text...")
                await asyncio.sleep(pause)

            except KeyboardInterrupt:
                logger.info("Shutdown signal received")
                break
            except Exception as e:
                logger.error(f"Error in main loop: {e}", exc_info=True)
                await asyncio.sleep(60)  # wait and retry

        await self.shutdown()

    async def _prospect_cycle(self, active_lists: list[dict]):
        """Run one prospecting cycle through the active lists."""
        # Single-list targeting override
        if TARGET_LIST_OVERRIDE:
            active_lists = [{
                "name": f"Targeted List {TARGET_LIST_OVERRIDE}",
                "smart_list_id": int(TARGET_LIST_OVERRIDE),
                "daily_budget": DAILY_TEXT_LIMIT,
                "time_block": "all",
                "description": "Targeted single-list run",
            }]

        for plist in active_lists:
            list_name = plist["name"]
            budget = plist.get("daily_budget", 30)
            # A list is "fresh inquiry" if its FUB filter selects by inquiry
            # activity, OR if its name matches our convention. Voice-first
            # logic trusts this flag to identify hot leads.
            list_filter = plist.get("filter", {}) or {}
            is_fresh_inquiry_list = (
                "inquiry" in str(list_filter.get("lastActivity", "")).lower()
                or list_name == "New Leads"
            )

            # Check how many we've sent for this list today
            sent_for_list = self.stats.texts_by_list.get(list_name, 0)
            if sent_for_list >= budget:
                continue

            # Fetch leads with rotating offset — cycles through full list
            offset = self.engine.get_list_offset(list_name)
            logger.info(f"Working list: {list_name} ({sent_for_list}/{budget}) offset={offset}")

            if "smart_list_id" in plist:
                leads = self.fub.get_people_by_smart_list(
                    plist["smart_list_id"], limit=FETCH_LIMIT_PER_LIST, offset=offset
                )
            elif "filter" in plist:
                leads = self.fub.get_people(
                    limit=FETCH_LIMIT_PER_LIST, offset=offset, **plist["filter"]
                )
            else:
                continue

            # Advance offset for next cycle (wraps to 0 at end of list)
            self.engine.advance_list_offset(list_name, FETCH_LIMIT_PER_LIST, len(leads))

            # Prioritize within the batch (hot leads first)
            leads = self.engine.prioritize_leads(leads)

            # Process each lead
            for lead in leads:
                # Both budgets exhausted? Stop entirely.
                text_done = (
                    sent_for_list >= budget
                    or self.engine.texts_sent_today >= DAILY_TEXT_LIMIT
                )
                voice_done = (
                    not self.voice
                    or self.engine.voice_calls_today >= VOICE_DAILY_CALL_LIMIT
                )
                if text_done and voice_done:
                    break

                # SYSTEM_BRAIN.md master decision loop:
                # ask the engine which channel(s) to use for THIS lead.
                channel = self.engine.decide_channel(
                    lead,
                    is_fresh_inquiry=is_fresh_inquiry_list,
                    voice_available=bool(self.voice),
                )
                if channel == "skip":
                    self.stats.leads_skipped += 1
                    continue

                # Voice-first (CALL or BOTH): place the call now.
                if channel in ("call", "both") and self.voice:
                    personalization = self.engine.extract_personalization(lead)
                    placed = await self._place_voice_call(
                        lead, personalization, reason="hot_inquiry"
                    )
                    if placed:
                        delay = random.uniform(
                            MIN_SECONDS_BETWEEN_TEXTS,
                            MAX_SECONDS_BETWEEN_TEXTS
                        )
                        await asyncio.sleep(delay)
                        # CALL only → done with this lead. BOTH → fall
                        # through and also send the backup text.
                        if channel == "call":
                            continue
                    elif channel == "call":
                        # Voice failed and we weren't supposed to text:
                        # fall through to text as a soft fallback.
                        pass

                # If text budget is exhausted, skip the rest of the text path
                if text_done:
                    continue

                # Skip contacts that keep failing at browser send
                if self._send_fail_counts.get(lead.id, 0) >= 2:
                    continue

                # Run through decision engine
                text_msg = self.engine.evaluate_lead(lead)
                if not text_msg:
                    self.stats.leads_skipped += 1
                    continue

                # Get personalization signals
                personalization = self.engine.extract_personalization(lead)

                # Compose message
                message = self.composer.compose_outbound(
                    text_msg.template_id,
                    personalization
                )
                text_msg.message = message

                # Send via browser
                phone = lead.best_phone
                success = await self.browser.send_text(
                    person_id=lead.id,
                    message=message,
                    phone_number=phone.number if phone else "",
                )

                if success:
                    # Record in decision engine
                    self.engine.record_sent(lead.id)

                    # Log to FUB API (for record keeping)
                    self.fub.log_text(lead.id, message, phone.number if phone else "")

                    # Log to local HTML activity page (instead of FUB notes tab)
                    activity.log(
                        "text_sent",
                        lead_id=lead.id,
                        lead_name=lead.full_name,
                        body=message,
                        meta={
                            "approach": text_msg.approach,
                            "template": text_msg.template_id,
                            "phone": phone.number if phone else "",
                        },
                    )

                    # Update stats
                    sent_for_list += 1
                    self.stats.texts_sent += 1
                    self.stats.texts_by_list[list_name] = sent_for_list

                    logger.info(
                        f"  ✓ [{self.stats.texts_sent}/{DAILY_TEXT_LIMIT}] "
                        f"{lead.full_name} ({text_msg.approach})"
                    )
                else:
                    self.stats.errors += 1
                    self._send_fail_counts[lead.id] = self._send_fail_counts.get(lead.id, 0) + 1
                    fails = self._send_fail_counts[lead.id]
                    logger.warning(
                        f"  ✗ Failed to send to {lead.full_name} "
                        f"(fail {fails}/2, {'skipping' if fails >= 2 else 'will retry'})"
                    )

                # Human-like delay between texts
                delay = random.uniform(
                    MIN_SECONDS_BETWEEN_TEXTS,
                    MAX_SECONDS_BETWEEN_TEXTS
                )
                await asyncio.sleep(delay)

    # ── Voice Calling ────────────────────────────────────

    async def _place_voice_call(
        self, lead, personalization: dict, reason: str
    ) -> bool:
        """Place an outbound voice call via ElevenLabs. Returns True on success."""
        if not self.voice:
            return False
        if self.engine.voice_calls_today >= VOICE_DAILY_CALL_LIMIT:
            logger.info(f"Daily voice limit reached ({VOICE_DAILY_CALL_LIMIT})")
            return False

        try:
            result = await self.voice.place_call(lead, personalization, reason)
        except VoiceAgentError as e:
            logger.warning(f"  ✗ Voice call failed for {lead.full_name}: {e}")
            self.stats.errors += 1
            return False
        except Exception as e:
            logger.error(f"  ✗ Unexpected voice error for {lead.full_name}: {e}",
                         exc_info=True)
            self.stats.errors += 1
            return False

        conversation_id = result.get("conversation_id")
        self.engine.record_voice_call(lead.id)
        self.stats.voice_calls_placed += 1

        if conversation_id:
            self.pending_voice_calls[conversation_id] = lead.id

        # Log to local HTML activity page (instead of FUB notes tab)
        activity.log(
            "voice_call",
            lead_id=lead.id,
            lead_name=lead.full_name,
            body=f"Placed outbound call. Reason: {reason}",
            meta={
                "reason": reason,
                "conversation_id": conversation_id,
                "phone": lead.best_phone.number if lead.best_phone else "",
            },
        )
        # Local-only call log
        self._log_call_local(lead, reason, conversation_id)

        # Log the call in FUB's UI (click "Log Call" — no dialing)
        # so Isaiah sees call counts on the FUB dashboard too.
        if self.browser and self.browser.logged_in:
            note = f"Outbound call. {lead.category_name}"
            try:
                await self.browser.log_call(lead.id, note=note, outcome="no answer")
            except Exception as e:
                logger.warning(f"Could not log call in FUB UI: {e}")

        logger.info(
            f"  📞 [{self.stats.voice_calls_placed}/{VOICE_DAILY_CALL_LIMIT}] "
            f"Voice call to {lead.full_name} ({reason})"
        )
        return True

    @staticmethod
    def _log_call_local(lead, reason: str, conversation_id: str | None):
        """Append a line to logs/calls.jsonl — local-only, never touches FUB."""
        import json as _json
        entry = {
            "timestamp": datetime.now(MST).isoformat(),
            "lead_id": lead.id,
            "name": lead.full_name,
            "phone": lead.best_phone.number if lead.best_phone else "",
            "source": lead.source or "",
            "category": lead.category,
            "category_name": lead.category_name,
            "reason": reason,
            "conversation_id": conversation_id or "",
        }
        call_log = Path("logs/calls.jsonl")
        call_log.parent.mkdir(exist_ok=True)
        with open(call_log, "a", encoding="utf-8") as f:
            f.write(_json.dumps(entry) + "\n")

    async def _voice_fallback_pass(self):
        """
        Place voice calls to leads who've ignored 2+ texts.
        Reads the existing ConversationState to count unanswered outbound texts.
        """
        if not self.voice:
            return
        if self.engine.voice_calls_today >= VOICE_DAILY_CALL_LIMIT:
            return

        # Find candidate leads from the response handler's conversation state
        candidates = []
        for pid, conv in self.response_handler.conversations.items():
            if conv.dead or conv.dnc or conv.appointment_set:
                continue
            unanswered = self._count_unanswered_outbound(conv)
            if unanswered <= 0:
                continue
            candidates.append((pid, unanswered))

        if not candidates:
            return

        # Highest unanswered first
        candidates.sort(key=lambda x: -x[1])

        for pid, unanswered in candidates:
            if self.engine.voice_calls_today >= VOICE_DAILY_CALL_LIMIT:
                break

            lead = self.fub.get_person(pid)
            if not lead:
                continue
            if not self.engine.should_voice_fallback(lead, unanswered):
                continue

            personalization = self.engine.extract_personalization(lead)
            await self._place_voice_call(lead, personalization, reason="text_fallback")

            # Pace between calls
            delay = random.uniform(
                MIN_SECONDS_BETWEEN_TEXTS,
                MAX_SECONDS_BETWEEN_TEXTS
            )
            await asyncio.sleep(delay)

    @staticmethod
    def _count_unanswered_outbound(conv) -> int:
        """How many of our last messages went unanswered (no inbound after them)?"""
        count = 0
        for msg in reversed(conv.messages):
            if msg.get("role") == "agent":
                count += 1
            else:
                break
        return count

    async def _drain_voice_results(self):
        """
        Poll ElevenLabs for finished voice calls and ingest their transcripts
        back into the FUB record + response handler intent classification.
        """
        if not self.voice or not self.pending_voice_calls:
            return

        now = time.time()
        if now - self._last_voice_drain < VOICE_DRAIN_INTERVAL_SECONDS:
            return
        self._last_voice_drain = now

        finished = []
        for conversation_id, lead_id in list(self.pending_voice_calls.items()):
            try:
                conv = await self.voice.get_conversation(conversation_id)
            except VoiceAgentError as e:
                logger.warning(f"Drain error for {conversation_id}: {e}")
                continue

            status = (conv.get("status") or "").lower()
            if status not in ("done", "completed", "ended", "failed"):
                continue  # still in progress

            finished.append(conversation_id)

            if status == "failed":
                logger.info(f"Voice call {conversation_id} failed")
                continue

            transcript = self.voice.transcript_text(conv)
            self.stats.voice_calls_completed += 1

            # Pull the lead name from the conversation metadata if available
            lead_name = ""
            try:
                lead_obj = self.fub.get_person(lead_id)
                if lead_obj:
                    lead_name = lead_obj.full_name
            except Exception:
                pass

            # Log full transcript to local HTML activity page
            duration = conv.get("metadata", {}).get("call_duration_secs", 0)
            activity.log(
                "voice_transcript",
                lead_id=lead_id,
                lead_name=lead_name or f"Lead {lead_id}",
                body=transcript or "(no transcript available)",
                meta={
                    "conversation_id": conversation_id,
                    "duration_secs": duration,
                    "status": status,
                },
            )

            # Run the transcript through the existing reply handler so the
            # voice call updates the same FUB stage/tags as a text reply would
            if transcript:
                lead_last_line = self._last_lead_utterance(conv)
                if lead_last_line:
                    try:
                        result = await self.response_handler.process_reply(
                            person_id=lead_id,
                            their_reply=lead_last_line,
                            original_message="(voice call)",
                        )
                        if result.get("action") == "book_appointment":
                            self.stats.voice_appointments += 1
                            logger.info(
                                f"🔥 Voice call booked appointment — lead {lead_id}"
                            )
                    except Exception as e:
                        logger.error(f"Error ingesting voice transcript: {e}")

        for cid in finished:
            self.pending_voice_calls.pop(cid, None)

    @staticmethod
    def _last_lead_utterance(conversation: dict) -> str:
        """Pull the last thing the lead said on the call (for intent classification)."""
        transcript = conversation.get("transcript") or []
        for turn in reversed(transcript):
            role = (turn.get("role") or "").lower()
            if role in ("user", "lead", "human"):
                return turn.get("message") or turn.get("text") or ""
        return ""

    def print_stats(self):
        """Print current session stats."""
        logger.info("=" * 40)
        logger.info("  SESSION STATS")
        logger.info(f"  Date: {self.stats.date}")
        logger.info(f"  Texts sent: {self.stats.texts_sent}/{DAILY_TEXT_LIMIT}")
        logger.info(f"  Voice calls placed: {self.stats.voice_calls_placed}/{VOICE_DAILY_CALL_LIMIT}")
        logger.info(f"  Voice calls completed: {self.stats.voice_calls_completed}")
        logger.info(f"  Voice appointments: {self.stats.voice_appointments}")
        logger.info(f"  Responses: {self.stats.responses_received}")
        logger.info(f"  Appointments: {self.stats.appointments_booked}")
        logger.info(f"  Skipped: {self.stats.leads_skipped}")
        logger.info(f"  Errors: {self.stats.errors}")
        for list_name, count in self.stats.texts_by_list.items():
            logger.info(f"  {list_name}: {count}")
        logger.info("=" * 40)

    async def shutdown(self):
        """Clean shutdown."""
        logger.info("Shutting down agent...")
        self.print_stats()
        if self.browser is not None:
            await self.browser.save_session()
            await self.browser.close()
        logger.info("Agent stopped. Have a good one, Chato ✌️")


# ── Entry Point ──────────────────────────────────────────

async def main():
    agent = ProspectingAgent()

    # Handle Ctrl+C gracefully
    def signal_handler(sig, frame):
        agent.running = False

    signal.signal(signal.SIGINT, signal_handler)

    await agent.start()


if __name__ == "__main__":
    mode_label = {
        "both": "TEXTS + CALLS",
        "text_only": "TEXTS ONLY",
        "call_only": "CALLS ONLY",
    }.get(AGENT_MODE, AGENT_MODE.upper())
    print(f"""
    ╔══════════════════════════════════════════╗
    ║   ISAIAH PROSPECTING AGENT               ║
    ║   Brian Burds Team — El Paso, TX         ║
    ║   FUB Number: (915) 974-3632             ║
    ║   Mode: {mode_label:<33}║
    ║                                          ║
    ║   Press Ctrl+C to stop                   ║
    ╚══════════════════════════════════════════╝
    """)
    asyncio.run(main())
