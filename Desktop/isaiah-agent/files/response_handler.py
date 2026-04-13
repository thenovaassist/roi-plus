"""
Response Handler V2 — Multi-Turn NEPQ Conversation Manager
Tracks conversation state, manages follow-up scheduling, and ensures
every thread ends with a defined next step (4 tiers).

Operates as the 5-person team:
- Qualifier: tracks NEPQ phase progression
- Nurturer: schedules re-engagement for warm leads
- Appointment Setter: escalates hot leads to booking
- Follow-Up Coordinator: never lets a thread die
"""
import logging
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional
from models import Lead
from message_composer import MessageComposer
from fub_api import FUBClient
import activity_logger as activity

logger = logging.getLogger(__name__)

CONVERSATION_LOG = Path("logs/conversations.jsonl")
FOLLOW_UP_QUEUE = Path("logs/follow_up_queue.json")


class ConversationState:
    """Tracks the state of a multi-turn conversation with a lead."""

    def __init__(self, person_id: int, lead_name: str = ""):
        self.person_id = person_id
        self.lead_name = lead_name
        self.messages = []          # Full message history: [{ role, message, timestamp }]
        self.current_nepq_phase = "connection"
        self.intent = ""
        self.next_step_tier = ""
        self.follow_up_date = None  # When to re-engage
        self.follow_up_days = 0
        self.turns = 0
        self.started_at = datetime.now().isoformat()
        self.last_activity = datetime.now().isoformat()
        self.appointment_set = False
        self.dnc = False
        self.dead = False           # Conversation ended (sold, wrong number, DNC)

    def add_outbound(self, message: str):
        self.messages.append({
            "role": "agent",
            "message": message,
            "timestamp": datetime.now().isoformat()
        })
        self.last_activity = datetime.now().isoformat()

    def add_inbound(self, message: str):
        self.messages.append({
            "role": "lead",
            "message": message,
            "timestamp": datetime.now().isoformat()
        })
        self.turns += 1
        self.last_activity = datetime.now().isoformat()

    def update_from_result(self, result: dict):
        self.intent = result.get("intent", self.intent)
        self.current_nepq_phase = result.get("nepq_phase", self.current_nepq_phase)
        self.next_step_tier = result.get("next_step_tier", self.next_step_tier)
        self.follow_up_days = result.get("follow_up_days", 0)

        if self.follow_up_days > 0:
            self.follow_up_date = (
                datetime.now() + timedelta(days=self.follow_up_days)
            ).isoformat()

        if result.get("action") == "book_appointment":
            self.appointment_set = True
        if result.get("action") == "add_dnc":
            self.dnc = True
            self.dead = True
        if self.intent in ["wrong_number", "already_sold"]:
            self.dead = True

    def to_dict(self) -> dict:
        return {
            "person_id": self.person_id,
            "lead_name": self.lead_name,
            "messages": self.messages,
            "current_nepq_phase": self.current_nepq_phase,
            "intent": self.intent,
            "next_step_tier": self.next_step_tier,
            "follow_up_date": self.follow_up_date,
            "follow_up_days": self.follow_up_days,
            "turns": self.turns,
            "started_at": self.started_at,
            "last_activity": self.last_activity,
            "appointment_set": self.appointment_set,
            "dnc": self.dnc,
            "dead": self.dead,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ConversationState":
        state = cls(data["person_id"], data.get("lead_name", ""))
        state.messages = data.get("messages", [])
        state.current_nepq_phase = data.get("current_nepq_phase", "connection")
        state.intent = data.get("intent", "")
        state.next_step_tier = data.get("next_step_tier", "")
        state.follow_up_date = data.get("follow_up_date")
        state.follow_up_days = data.get("follow_up_days", 0)
        state.turns = data.get("turns", 0)
        state.started_at = data.get("started_at", "")
        state.last_activity = data.get("last_activity", "")
        state.appointment_set = data.get("appointment_set", False)
        state.dnc = data.get("dnc", False)
        state.dead = data.get("dead", False)
        return state


class ResponseHandler:
    """Handles incoming text replies with full NEPQ conversation management."""

    # Intent → cooldown days. Used to escalate the contact-frequency rules
    # when a lead actively declines or is otherwise off-limits for a while.
    INTENT_COOLDOWNS = {
        "not_interested": 7,
        "market_skeptic": 7,
        "has_agent": 30,
        "already_sold": 90,
        "wrong_number": 365,    # effectively permanent
        "angry_stop": 365,      # DNC, permanent
    }

    def __init__(self, fub: FUBClient, composer: MessageComposer, engine=None):
        self.fub = fub
        self.composer = composer
        self.engine = engine  # Optional reference to DecisionEngine for cooldown updates
        self.conversations = {}  # person_id -> ConversationState
        self._load_conversations()

    # ── Core: Process Incoming Reply ─────────────────────

    async def process_reply(self, person_id: int, their_reply: str,
                            original_message: str = "") -> dict:
        """
        Process an incoming reply using NEPQ multi-turn logic.
        Returns: { intent, nepq_phase, reply, action, action_detail, next_step_tier, follow_up_days }
        """
        # Get or create conversation state
        conv = self._get_or_create_conversation(person_id)

        # Don't respond to DNC'd contacts
        if conv.dnc:
            logger.info(f"Skipping DNC contact {person_id}")
            return {"intent": "dnc", "reply": "", "action": "none"}

        # Get lead context from FUB
        lead = self.fub.get_person(person_id)
        if not lead:
            logger.warning(f"Could not fetch lead {person_id} from FUB")
            return {"intent": "error", "reply": "", "action": "none"}

        # Record their message
        conv.add_inbound(their_reply)
        conv.lead_name = lead.first_name

        # Log the inbound reply to the activity HTML page
        activity.log("reply_received", person_id, lead.full_name, their_reply,
                     meta={"turn": conv.turns})

        # Build enriched context
        lead_context = {
            "stage": lead.stage,
            "tags": lead.tags,
            "street": lead.street_name,
            "ai_summary": lead.ai_summary,
            "source": lead.source,
            "city": lead.city,
            "lead_type": self._determine_lead_type(lead),
            "timeframe": lead.timeframe,
            "motivations": self._extract_motivations(lead),
            "last_nepq_phase": conv.current_nepq_phase,
        }

        # Classify and generate reply with full conversation history
        result = self.composer.classify_and_reply(
            lead_name=lead.first_name,
            original_message=original_message or self._get_last_outbound(conv),
            their_reply=their_reply,
            lead_context=lead_context,
            conversation_history=conv.messages[:-1],  # exclude the one we just added
        )

        # Update conversation state
        conv.update_from_result(result)

        # Record our reply
        reply_text = result.get("reply", "")
        if reply_text:
            conv.add_outbound(reply_text)

        # Execute CRM actions
        await self._execute_action(person_id, lead, result, conv)

        # Log the conversation
        self._log_conversation(person_id, lead, their_reply, result, conv)

        # Save state
        self._save_conversations()

        return result

    # ── Record Outbound (when we send the first text) ────

    def record_outbound(self, person_id: int, message: str, lead_name: str = ""):
        """Record that we sent an outbound text to start or continue a conversation."""
        conv = self._get_or_create_conversation(person_id)
        conv.lead_name = lead_name
        conv.add_outbound(message)
        self._save_conversations()

    # ── Follow-Up Queue Management ───────────────────────

    def get_due_follow_ups(self) -> list[dict]:
        """Get all conversations that need a follow-up today."""
        now = datetime.now()
        due = []

        for pid, conv in self.conversations.items():
            if conv.dead or conv.dnc or conv.appointment_set:
                continue

            if conv.follow_up_date:
                follow_up_dt = datetime.fromisoformat(conv.follow_up_date)
                if follow_up_dt <= now:
                    due.append({
                        "person_id": pid,
                        "lead_name": conv.lead_name,
                        "intent": conv.intent,
                        "nepq_phase": conv.current_nepq_phase,
                        "next_step_tier": conv.next_step_tier,
                        "turns": conv.turns,
                        "days_since_last": (now - datetime.fromisoformat(conv.last_activity)).days,
                    })

        # Sort by priority: hot leads first
        priority = {
            "1_appointment": 0, "2_callback": 1,
            "3_email_info": 2, "4_seed_planted": 3
        }
        due.sort(key=lambda x: priority.get(x["next_step_tier"], 99))

        return due

    def get_follow_up_template(self, conv_data: dict) -> str:
        """Determine the right follow-up template based on conversation state."""
        tier = conv_data.get("next_step_tier", "")
        intent = conv_data.get("intent", "")
        phase = conv_data.get("nepq_phase", "")

        # Tier 1: They were supposed to schedule — nudge
        if tier == "1_appointment":
            return "appointment_follow_up"

        # Tier 2: Callback was scheduled — check in
        if tier == "2_callback":
            return "callback_follow_up"

        # Tier 3: Info was sent — follow up on it
        if tier == "3_email_info":
            return "info_follow_up"

        # Tier 4: Seed planted — re-engage with curiosity
        if intent == "not_interested":
            return "curiosity_re_engage"
        if intent == "market_skeptic":
            return "market_update_re_engage"

        return "general_check_in"

    # ── CRM Action Execution ─────────────────────────────

    async def _execute_action(self, person_id: int, lead: Lead,
                              result: dict, conv: ConversationState):
        action = result.get("action", "none")
        detail = result.get("action_detail", "")
        tier = result.get("next_step_tier", "")

        lead_name = lead.full_name if lead else f"Lead {person_id}"

        if action == "add_dnc":
            self.fub.add_tag(person_id, "DNC")
            self.fub.add_tag(person_id, "DNC-Requested")
            activity.log("dnc", person_id, lead_name,
                         f"Lead requested removal. {detail}",
                         meta={"nepq_phase": conv.current_nepq_phase})
            logger.info(f"DNC — person {person_id}")

        elif action == "update_stage":
            self.fub.update_person(person_id, {"stage": detail})
            activity.log("stage_updated", person_id, lead_name,
                         f"Stage updated to '{detail}'",
                         meta={"nepq_phase": conv.current_nepq_phase})
            logger.info(f"Stage → '{detail}' — person {person_id}")

        elif action == "add_note":
            activity.log("intent_classified", person_id, lead_name, detail,
                         meta={"nepq_phase": conv.current_nepq_phase})

        elif action == "book_appointment":
            self.fub.add_tag(person_id, "Appointment-Requested")
            self.fub.add_tag(person_id, "Hot Lead")
            activity.log("appointment_set", person_id, lead_name,
                         f"APPOINTMENT READY: {detail}",
                         meta={
                             "turns": conv.turns,
                             "nepq_phase": conv.current_nepq_phase,
                             "tier": tier,
                         })
            logger.info(f"🔥 APPOINTMENT — person {person_id} ({lead_name})!")

        elif action == "schedule_followup":
            days = result.get("follow_up_days", 3)
            follow_date = (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")
            activity.log("followup_scheduled", person_id, lead_name,
                         f"Follow-up scheduled for {follow_date}. {detail}",
                         meta={"days": days, "tier": tier})
            logger.info(f"Follow-up in {days} days — person {person_id}")

        elif action == "send_info":
            self.fub.add_tag(person_id, "Info-Requested")
            activity.log("info_request", person_id, lead_name,
                         f"Lead wants info sent. Converting to callback. {detail}")
            logger.info(f"Info request → callback — person {person_id}")

        # Tag conversation progress for FUB visibility
        if tier == "1_appointment" and action != "book_appointment":
            self.fub.add_tag(person_id, "Near-Appointment")
        elif tier == "2_callback":
            self.fub.add_tag(person_id, "Callback-Scheduled")

        # Smart cooldown: escalate frequency limit based on classified intent
        # so we don't keep hammering leads who declined or are unreachable.
        intent = result.get("intent", "")
        if self.engine and intent in self.INTENT_COOLDOWNS:
            self.engine.set_cooldown(
                person_id,
                days=self.INTENT_COOLDOWNS[intent],
                reason=f"intent={intent}",
            )

    # ── Conversation State Management ────────────────────

    def _get_or_create_conversation(self, person_id: int) -> ConversationState:
        if person_id not in self.conversations:
            self.conversations[person_id] = ConversationState(person_id)
        return self.conversations[person_id]

    def _get_last_outbound(self, conv: ConversationState) -> str:
        for msg in reversed(conv.messages):
            if msg["role"] == "agent":
                return msg["message"]
        return ""

    def _determine_lead_type(self, lead: Lead) -> str:
        tags_lower = [t.lower() for t in lead.tags]
        stage_lower = (lead.stage or "").lower()

        if any("seller" in t or "sell" in t for t in tags_lower) or "seller" in stage_lower:
            return "seller"
        if any("buyer" in t or "buy" in t for t in tags_lower) or "buyer" in stage_lower:
            return "buyer"
        if any("active on" in t for t in tags_lower):
            return "active_browser"
        if "past client" in stage_lower or "closed" in stage_lower:
            return "past_client"
        return "seller"  # default

    def _extract_motivations(self, lead: Lead) -> list[str]:
        motivations = []
        for tag in lead.tags:
            tag_lower = tag.lower()
            if "downsiz" in tag_lower: motivations.append("downsizing")
            elif "relocat" in tag_lower: motivations.append("relocating")
            elif "divorce" in tag_lower: motivations.append("life_change")
            elif "probate" in tag_lower: motivations.append("probate")
            elif "off-market" in tag_lower or "off market" in tag_lower: motivations.append("off_market")
            elif "cash" in tag_lower: motivations.append("cash_buyer_interest")
            elif "pre-approved" in tag_lower or "preapproved" in tag_lower: motivations.append("pre_approved")
            elif "military" in tag_lower or "fort bliss" in tag_lower: motivations.append("military")
        return motivations

    # ── Logging & Persistence ────────────────────────────

    def _log_conversation(self, person_id: int, lead: Lead,
                          their_reply: str, result: dict,
                          conv: ConversationState):
        CONVERSATION_LOG.parent.mkdir(exist_ok=True)
        entry = {
            "timestamp": datetime.now().isoformat(),
            "person_id": person_id,
            "name": lead.full_name,
            "turn": conv.turns,
            "their_reply": their_reply,
            "intent": result.get("intent", ""),
            "nepq_phase": result.get("nepq_phase", ""),
            "our_reply": result.get("reply", ""),
            "action": result.get("action", ""),
            "next_step_tier": result.get("next_step_tier", ""),
            "follow_up_days": result.get("follow_up_days", 0),
        }
        with open(CONVERSATION_LOG, "a") as f:
            f.write(json.dumps(entry) + "\n")

    def _save_conversations(self):
        """Persist conversation states to disk."""
        data = {str(pid): conv.to_dict() for pid, conv in self.conversations.items()}
        FOLLOW_UP_QUEUE.parent.mkdir(exist_ok=True)
        with open(FOLLOW_UP_QUEUE, "w") as f:
            json.dump(data, f, indent=2)

    def _load_conversations(self):
        """Load conversation states from disk."""
        if FOLLOW_UP_QUEUE.exists():
            try:
                with open(FOLLOW_UP_QUEUE) as f:
                    data = json.load(f)
                for pid_str, conv_data in data.items():
                    self.conversations[int(pid_str)] = ConversationState.from_dict(conv_data)
                logger.info(f"Loaded {len(self.conversations)} conversation states")
            except Exception as e:
                logger.error(f"Error loading conversations: {e}")

    # ── Analytics & Reporting ────────────────────────────

    def get_conversation_summary(self) -> dict:
        """Get a summary of all active conversations for reporting."""
        summary = {
            "total_active": 0,
            "total_dead": 0,
            "appointments_set": 0,
            "by_intent": {},
            "by_nepq_phase": {},
            "by_tier": {},
            "follow_ups_due_today": 0,
            "avg_turns_to_appointment": 0,
        }

        appointment_turns = []

        for pid, conv in self.conversations.items():
            if conv.dead:
                summary["total_dead"] += 1
                continue

            summary["total_active"] += 1

            if conv.appointment_set:
                summary["appointments_set"] += 1
                appointment_turns.append(conv.turns)

            intent = conv.intent or "unknown"
            summary["by_intent"][intent] = summary["by_intent"].get(intent, 0) + 1

            phase = conv.current_nepq_phase or "unknown"
            summary["by_nepq_phase"][phase] = summary["by_nepq_phase"].get(phase, 0) + 1

            tier = conv.next_step_tier or "unknown"
            summary["by_tier"][tier] = summary["by_tier"].get(tier, 0) + 1

            if conv.follow_up_date:
                follow_dt = datetime.fromisoformat(conv.follow_up_date)
                if follow_dt.date() <= datetime.now().date():
                    summary["follow_ups_due_today"] += 1

        if appointment_turns:
            summary["avg_turns_to_appointment"] = round(
                sum(appointment_turns) / len(appointment_turns), 1
            )

        return summary
