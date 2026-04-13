"""
Reply Monitor — Detects, reads, and responds to incoming text replies.

Flow:
  1. Poll FUB API for new incoming texts on recently-contacted leads
  2. Read the full conversation via browser (API hides message bodies)
  3. Pull full context: AI summary, notes, call summaries, colleague history
  4. Feed everything to the NEPQ response handler
  5. Send reply via browser
  6. Tag Isaiah in FUB notes when stuck or unsure

This is the "listening" half of the prospecting agent. Without it,
the agent is a one-way blaster. With it, it's a real conversationalist.
"""
import asyncio
import json
import logging
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from fub_api import FUBClient
from browser_agent import BrowserAgent
from message_composer import MessageComposer
from response_handler import ResponseHandler
from decision_engine import DecisionEngine
import activity_logger as activity
import system_brain

logger = logging.getLogger(__name__)

# How often to poll for replies (seconds)
REPLY_CHECK_INTERVAL = 180  # 3 minutes
# Max contacts to check per cycle (avoid hammering FUB API)
MAX_CHECKS_PER_CYCLE = 50
# After N consecutive failures on the same contact, skip for the day
MAX_REPLY_FAILURES = 2

# Persist which incoming messages we've already processed
PROCESSED_REPLIES_PATH = Path("logs/processed_replies.json")


class ReplyMonitor:
    """Watches for and handles incoming text replies."""

    def __init__(
        self,
        fub: FUBClient,
        browser: BrowserAgent,
        composer: MessageComposer,
        engine: DecisionEngine,
        response_handler: ResponseHandler,
    ):
        self.fub = fub
        self.browser = browser
        self.composer = composer
        self.engine = engine
        self.response_handler = response_handler
        self._last_check = 0.0
        self._fail_counts: dict[int, int] = {}  # person_id -> consecutive failures
        self._processed: set[int] = set()  # message IDs we've already handled
        self._load_processed()

    # ── Main Entry Point ────────────────────────────────

    async def check_and_respond(self):
        """
        Called from main loop. Throttled to REPLY_CHECK_INTERVAL.
        Scans recently-texted contacts for new incoming messages,
        reads the full conversation, and responds.
        """
        now = time.time()
        if now - self._last_check < REPLY_CHECK_INTERVAL:
            return
        self._last_check = now

        # Get the list of person IDs we've contacted recently
        candidates = self._get_check_candidates()
        if not candidates:
            return

        logger.info(f"Reply monitor: checking {len(candidates)} contacts for replies")
        replies_found = 0

        for person_id in candidates[:MAX_CHECKS_PER_CYCLE]:
            # Skip contacts that keep failing
            if self._fail_counts.get(person_id, 0) >= MAX_REPLY_FAILURES:
                continue

            try:
                reply = await self._check_one(person_id)
                if reply:
                    replies_found += 1
            except Exception as e:
                logger.error(f"Reply monitor error for {person_id}: {e}")
                self._fail_counts[person_id] = self._fail_counts.get(person_id, 0) + 1

            # Small delay between API calls
            await asyncio.sleep(0.5)

        if replies_found:
            logger.info(f"Reply monitor: processed {replies_found} new replies")

    # ── Single Contact Check ────────────────────────────

    async def _check_one(self, person_id: int) -> bool:
        """
        Check one contact for a new incoming text. If found,
        gather context, compose reply, and send.
        Returns True if a reply was found and handled.
        """
        # Step 1: API detection — is there a new incoming message?
        latest_incoming = self.fub.get_recent_incoming(person_id)
        if not latest_incoming:
            return False

        msg_id = latest_incoming.get("id")
        if not msg_id or msg_id in self._processed:
            return False

        # Step 2: Determine if this is actually new (after our last outbound)
        texts = self.fub.get_text_messages(person_id, limit=10)
        last_outbound_time = None
        for msg in texts:
            if not msg.get("isIncoming"):
                last_outbound_time = msg.get("created") or msg.get("sent")
                break

        incoming_time = latest_incoming.get("created") or latest_incoming.get("sent") or ""
        if last_outbound_time and incoming_time and incoming_time < last_outbound_time:
            # This incoming message is older than our last outbound — already handled
            self._processed.add(msg_id)
            self._save_processed()
            return False

        logger.info(f"New reply detected from person {person_id} (msg {msg_id})")

        # Step 3: Read the actual conversation via browser
        # (API hides message bodies)
        reply_text = ""
        conversation = []
        if self.browser and self.browser.logged_in:
            conversation = await self.browser.read_conversation(person_id)
            # The latest inbound message is the reply we need to handle
            for msg in reversed(conversation):
                if msg["role"] in ("lead", "unknown"):
                    reply_text = msg["message"]
                    break

        if not reply_text:
            # Browser couldn't read the conversation — tag Isaiah
            self._tag_isaiah(
                person_id,
                "Reply detected but couldn't read the message via browser. "
                "Please check this conversation manually."
            )
            self._processed.add(msg_id)
            self._save_processed()
            return True

        # Step 4: Gather full context
        context = self._gather_full_context(person_id, conversation)

        logger.info(
            f"Processing reply from {context.get('name', person_id)}: "
            f"\"{reply_text[:80]}\""
        )

        # Step 5: Check if we should auto-reply or escalate to Isaiah
        should_escalate, escalation_reason = self._should_escalate(
            reply_text, context
        )

        if should_escalate:
            self._tag_isaiah(person_id, escalation_reason)
            activity.log(
                "reply_escalated", person_id,
                context.get("name", f"Lead {person_id}"),
                f"Escalated: {escalation_reason}. Reply: {reply_text[:200]}",
            )
            self._processed.add(msg_id)
            self._save_processed()
            return True

        # Step 6: Process through NEPQ response handler
        lead = self.fub.get_person(person_id)
        if not lead:
            self._tag_isaiah(person_id, "Could not load lead profile to respond")
            self._processed.add(msg_id)
            self._save_processed()
            return True

        # Build the original message (last outbound we sent)
        original_message = ""
        for msg in conversation:
            if msg["role"] == "agent":
                original_message = msg["message"]
                break

        # Enrich context for the composer
        lead_context = {
            "stage": lead.stage,
            "tags": lead.tags,
            "street": lead.street_name,
            "ai_summary": context.get("ai_summary", ""),
            "source": lead.source,
            "city": lead.city,
            "lead_type": self._determine_lead_type(lead),
            "timeframe": lead.timeframe,
            "motivations": self._extract_motivations(lead),
            "last_nepq_phase": context.get("last_nepq_phase", "connection"),
            # SYSTEM_BRAIN enrichment
            "category": lead.category,
            "category_name": lead.category_name,
            # Full context (colleague history, call summaries, notes)
            "call_summaries": context.get("call_summaries", []),
            "colleague_interactions": context.get("colleague_interactions", []),
            "previous_conversation_summary": context.get("conversation_summary", ""),
        }

        # Build conversation history for multi-turn awareness
        conv_history = []
        for msg in conversation:
            if msg["role"] in ("agent", "lead"):
                conv_history.append({
                    "role": msg["role"],
                    "message": msg["message"],
                })

        result = self.composer.classify_and_reply(
            lead_name=lead.first_name,
            original_message=original_message,
            their_reply=reply_text,
            lead_context=lead_context,
            conversation_history=conv_history,
        )

        # Step 7: Send the reply via browser
        reply_msg = result.get("reply", "")
        if reply_msg and self.browser and self.browser.logged_in:
            phone = lead.best_phone
            success = await self.browser.send_text(
                person_id=person_id,
                message=reply_msg,
                phone_number=phone.number if phone else "",
            )

            if success:
                # Record in response handler
                await self.response_handler.process_reply(
                    person_id=person_id,
                    their_reply=reply_text,
                    original_message=original_message,
                )

                activity.log(
                    "reply_handled", person_id,
                    context.get("name", f"Lead {person_id}"),
                    f"Reply: \"{reply_text[:100]}\" -> Sent: \"{reply_msg[:100]}\"",
                    meta={
                        "intent": result.get("intent", ""),
                        "nepq_phase": result.get("nepq_phase", ""),
                        "action": result.get("action", ""),
                        "next_step_tier": result.get("next_step_tier", ""),
                    },
                )
                logger.info(
                    f"Replied to {context.get('name', person_id)} "
                    f"(intent={result.get('intent')}, tier={result.get('next_step_tier')})"
                )
            else:
                self._tag_isaiah(
                    person_id,
                    f"Reply composed but browser send failed. "
                    f"Their message: \"{reply_text[:100]}\" "
                    f"Proposed reply: \"{reply_msg[:100]}\""
                )
        elif reply_msg:
            # No browser — log what we would have sent
            self._tag_isaiah(
                person_id,
                f"Reply needed (no browser). Their message: \"{reply_text[:100]}\" "
                f"Suggested reply: \"{reply_msg[:100]}\""
            )

        self._processed.add(msg_id)
        self._save_processed()
        return True

    # ── Context Gathering ───────────────────────────────

    def _gather_full_context(self, person_id: int, conversation: list) -> dict:
        """
        Pull everything about this contact so the reply doesn't
        sound like a broken record. Merges FUB profile, notes,
        call summaries, colleague interactions, and the full
        conversation thread.
        """
        ctx = self.fub.get_full_context(person_id)

        # Merge browser-scraped conversation (has actual message bodies)
        # with API data (has metadata like delivery status)
        ctx["browser_conversation"] = conversation

        # Build a one-paragraph summary of what's happened so far
        # so the composer doesn't repeat what was already discussed
        summary_parts = []

        # Who else on the team has talked to them
        colleagues = ctx.get("colleague_interactions", [])
        if colleagues:
            others = [c for c in colleagues if c.lower() != "isaiah aranda"]
            if others:
                summary_parts.append(
                    f"Team members who've also reached out: {', '.join(others)}"
                )

        # Call summaries
        for cs in ctx.get("call_summaries", [])[:3]:
            summary_parts.append(
                f"Note from {cs.get('by', 'team')} ({cs.get('date', '')[:10]}): "
                f"{cs.get('body', '')[:150]}"
            )

        # AI summary
        if ctx.get("ai_summary"):
            summary_parts.append(f"FUB AI Summary: {ctx['ai_summary'][:200]}")

        # Previous conversation turns
        conv_count = len([m for m in conversation if m["role"] == "agent"])
        if conv_count > 1:
            summary_parts.append(
                f"We've sent {conv_count} messages so far in this thread"
            )

        ctx["conversation_summary"] = "\n".join(summary_parts) if summary_parts else ""

        # Get the last NEPQ phase from response handler state
        conv_state = self.response_handler.conversations.get(person_id)
        if conv_state:
            ctx["last_nepq_phase"] = conv_state.current_nepq_phase
        else:
            ctx["last_nepq_phase"] = "connection"

        return ctx

    # ── Escalation Logic ────────────────────────────────

    def _should_escalate(self, reply_text: str, context: dict) -> tuple[bool, str]:
        """
        Determine if we should tag Isaiah instead of auto-replying.
        Returns (should_escalate, reason).
        """
        reply_lower = reply_text.lower().strip()

        # Angry / hostile — don't risk an AI reply making it worse
        hostile_signals = [
            "fuck", "lawsuit", "attorney", "lawyer", "sue you",
            "report you", "harassment", "harassing", "stalking",
            "police", "cops", "restraining order",
        ]
        if any(s in reply_lower for s in hostile_signals):
            return True, (
                f"Hostile/legal response detected. "
                f"Reply: \"{reply_text[:200]}\". Handle personally."
            )

        # Appointment confirmed with specific details — Isaiah should see
        if any(s in reply_lower for s in [
            "see you", "confirmed", "i'll be there", "on my way",
            "sounds good what's the address", "where do i go",
        ]):
            return True, (
                f"Appointment confirmation detected. "
                f"Reply: \"{reply_text[:200]}\". Confirm details personally."
            )

        # Spanish reply — Isaiah should handle bilingual personally
        # (basic detection: common Spanish words not used in English)
        spanish_signals = [
            "hola", "gracias", "buenas", "quiero", "necesito",
            "cuanto", "cuando", "donde", "estoy", "tengo",
            "interesado", "vender", "comprar", "casa",
        ]
        spanish_count = sum(1 for s in spanish_signals if s in reply_lower)
        if spanish_count >= 2:
            return True, (
                f"Spanish reply detected. "
                f"Reply: \"{reply_text[:200]}\". "
                f"Respond personally — bilingual is your superpower."
            )

        # Very long reply (complex situation) — better for human touch
        if len(reply_text) > 500:
            return True, (
                f"Long/complex reply ({len(reply_text)} chars). "
                f"Reply: \"{reply_text[:200]}...\". Review and respond personally."
            )

        # Colleague already heavily involved
        colleagues = context.get("colleague_interactions", [])
        non_isaiah = [c for c in colleagues if c.lower() != "isaiah aranda"]
        if len(non_isaiah) >= 2:
            return True, (
                f"Multiple team members involved ({', '.join(non_isaiah)}). "
                f"Reply: \"{reply_text[:200]}\". Coordinate before responding."
            )

        return False, ""

    # ── Isaiah Tagging ──────────────────────────────────

    def _tag_isaiah(self, person_id: int, issue: str):
        """Add a note in FUB tagging Isaiah when the agent needs help."""
        note = f"@Isaiah — {issue}"
        try:
            self.fub.add_note(person_id, note)
            logger.info(f"Tagged Isaiah on person {person_id}: {issue[:80]}")
        except Exception as e:
            logger.error(f"Could not add note for {person_id}: {e}")

        activity.log(
            "escalated_to_isaiah", person_id, f"Lead {person_id}",
            issue[:300],
        )

    # ── Candidate Selection ─────────────────────────────

    def _get_check_candidates(self) -> list[int]:
        """
        Get the list of person IDs to check for replies.
        Prioritizes most recently contacted, includes all contacts
        from the last 3 days (matches the cooldown window).
        """
        candidates = set()

        # Today's contacted
        candidates.update(self.engine.contacted_today)

        # Yesterday's + day-before from cooldowns
        # (anyone on cooldown was contacted recently)
        now = datetime.now()
        for lid, until_str in self.engine.cooldown_until.items():
            try:
                until = datetime.fromisoformat(until_str)
                # Only check contacts whose cooldown was set in the last 3 days
                # (these are the ones we recently texted)
                if until > now:
                    candidates.add(int(lid))
            except (ValueError, TypeError):
                continue

        # Also check active conversations from response handler
        for pid in self.response_handler.conversations:
            conv = self.response_handler.conversations[pid]
            if not conv.dead and not conv.dnc:
                candidates.add(int(pid))

        return sorted(candidates)

    # ── Helpers ─────────────────────────────────────────

    def _determine_lead_type(self, lead) -> str:
        tags_lower = [t.lower() for t in (lead.tags or [])]
        stage_lower = (lead.stage or "").lower()
        if any("buyer" in t or "buy" in t for t in tags_lower) or "buyer" in stage_lower:
            return "buyer"
        if any("active on" in t for t in tags_lower):
            return "active_browser"
        if "past client" in stage_lower or "closed" in stage_lower:
            return "past_client"
        return "seller"

    def _extract_motivations(self, lead) -> list[str]:
        motivations = []
        for tag in (lead.tags or []):
            tl = tag.lower()
            if "downsiz" in tl: motivations.append("downsizing")
            elif "relocat" in tl: motivations.append("relocating")
            elif "divorce" in tl: motivations.append("life_change")
            elif "off-market" in tl or "off market" in tl: motivations.append("off_market")
            elif "military" in tl or "fort bliss" in tl: motivations.append("military")
        return motivations

    # ── Persistence ─────────────────────────────────────

    def _load_processed(self):
        if PROCESSED_REPLIES_PATH.exists():
            try:
                data = json.loads(PROCESSED_REPLIES_PATH.read_text())
                self._processed = set(data.get("processed_ids", []))
                logger.info(f"Loaded {len(self._processed)} processed reply IDs")
            except Exception:
                self._processed = set()

    def _save_processed(self):
        try:
            PROCESSED_REPLIES_PATH.parent.mkdir(exist_ok=True)
            # Keep only the last 5000 IDs to prevent unbounded growth
            recent = sorted(self._processed)[-5000:]
            PROCESSED_REPLIES_PATH.write_text(
                json.dumps({"processed_ids": recent}, indent=2)
            )
        except Exception as e:
            logger.error(f"Could not save processed replies: {e}")
