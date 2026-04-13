"""
Decision Engine — The brain of the prospecting agent.
Implements Isaiah's playbook logic: who to text, when, what approach, which template.
"""
import json
import os
import random
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional
from models import Lead, TextMessage
from config import (
    should_skip, get_intro, APPROACH_MAP, TIME_BLOCKS,
    PRIORITY_LISTS, DAILY_TEXT_LIMIT,
    VOICE_DAILY_CALL_LIMIT, VOICE_HOT_LEAD_FIRST_TOUCH,
    VOICE_FALLBACK_AFTER_N_TEXTS,
    AGENT_MODE, TONE_OVERRIDE,
)
import system_brain

CONTACT_STATE_PATH = Path("logs/contact_state.json")

logger = logging.getLogger(__name__)


class DecisionEngine:
    """Applies playbook rules to decide who gets texted and how."""

    def __init__(self, fub=None):
        self.texts_sent_today = 0
        self.last_template_used = ""
        self.contacted_today = set()  # person IDs already texted today
        self.template_history = []    # last N templates used for rotation
        # Voice calling counters
        self.voice_calls_today = 0
        self.voice_called_ids = set()        # person IDs called today
        self.voice_call_history: dict[int, datetime] = {}  # last call time per lead
        # Multi-day cooldown: lead_id -> ISO timestamp until which we shouldn't contact
        self.cooldown_until: dict[int, str] = {}
        # Today's date — used to detect day rollover on load
        self._state_date = datetime.now().strftime("%Y-%m-%d")
        # List rotation: offset per smart list, persists across days
        self.list_offsets: dict[str, int] = {}
        # Team-member exclusion set: emails + normalized names of FUB users
        # (agents, brokers, lenders) so we never spam our own team.
        self._team_emails: set[str] = set()
        self._team_names: set[str] = set()
        if fub is not None:
            self._load_team_members(fub)
        # Load any persisted state from disk so a daemon restart doesn't
        # forget who we already touched today.
        self._load_state()

    def _load_team_members(self, fub):
        """Pull the FUB user list and build the exclusion sets."""
        try:
            users = fub.get_users()
            for u in users:
                email = (u.get("email") or "").lower().strip()
                name = (u.get("name") or "").lower().strip()
                if email:
                    self._team_emails.add(email)
                if name:
                    self._team_names.add(" ".join(name.split()))
            logger.info(
                f"Loaded team exclusion list: {len(self._team_emails)} emails, "
                f"{len(self._team_names)} names"
            )
        except Exception as e:
            logger.warning(f"Could not load FUB users for team exclusion: {e}")

    # ── Comprehensive "Do Not Contact" Categories ────────

    # SOURCES — exact match (case-insensitive)
    _SKIP_SOURCES_EXACT = {
        # Pros / industry
        "agent", "agents", "realtor", "realtors", "broker", "brokers",
        "lender", "lenders", "vendor", "vendors", "company", "companies",
        "trec",                     # Texas Real Estate Commission — licensed agents
        "agent_pronto", "agentlead",
        "past agent input",
        # Personal / sphere
        "personal", "personal referral", "family", "friend", "friends",
        "sphere", "soi", "past client", "past_client",
    }

    # SOURCES — substring match (specific phrases only, no single short words)
    _SKIP_SOURCES_CONTAINS = (
        "soi ",
        "referral from past client",
        "agent referral", "realtor referral",
        "title company", "title officer",
        "loan officer", "loan-officer",
    )

    # STAGES — exact match (lowercase). Existing-client / closed-deal stages.
    _SKIP_STAGES = {
        "under contract", "active listing", "listing agreement",
        "closed", "past client", "sphere",
    }

    # TAGS — exact match (lowercase). Catches direct labels like "Vendor", "Agent"
    _SKIP_TAGS_EXACT = {
        # Pros / team
        "agent", "agents", "realtor", "realtors", "broker", "brokers",
        "lender", "lenders", "loan officer", "team member", "team",
        "internal", "real estate agent", "other agent",
        "zillow flex agent",
        # Vendors / industry
        "vendor", "vendors", "title", "title officer", "escrow", "escrow officer",
        "inspector", "home inspector", "pest inspector", "appraiser",
        "photographer", "stager", "contractor", "attorney", "lawyer", "insurance",
        # Personal / sphere
        "personal", "family", "friend", "friends", "sphere", "soi",
        # Opt-outs (HARD STOP — never text these)
        "opted out - texts", "opted out - emails", "opted out",
        # Bad data
        "spam", "junk", "test", "fake", "bot", "deceased", "bankruptcy",
        "do not text", "dnt",
        "revaluate_suspicious",
    }

    # TAGS — substring patterns (Firepoint / imported structured tags)
    # NEVER add bare single-word patterns here — "Imported Agent: Brian Burds"
    # would falsely match on bare "agent". Only structured multi-word patterns
    # like "Lead Type: X" or "Status: X" are safe.
    _SKIP_TAG_PATTERNS = (
        "lead type: agent", "lead type:agent",
        "lead type: realtor", "lead type:realtor",
        "lead type: broker", "lead type:broker",
        "lead type: lender", "lead type:lender",
        "lead type: vendor", "lead type:vendor",
        # Firepoint / imported status flags
        "status: do not contact",
        "stage: do not contact",
        "stage: junk",
        "status: junk",
    )

    # EMAIL local-part (before @) — substring match
    _SKIP_EMAIL_LOCAL_CONTAINS = (
        "realtor", "agent", "broker", "loanofficer", "loan-officer",
        "title", "escrow", "appraiser", "auto_generated",
    )

    # EMAIL local-part — exact match (whole local part equals one of these)
    _SKIP_EMAIL_LOCAL_EXACT = {
        "info", "admin", "support", "noreply", "no-reply",
        "donotreply", "do-not-reply", "contact", "hello",
    }

    def _should_skip_for_role(self, lead) -> tuple[bool, str]:
        """
        Comprehensive role-based skip check. Returns (should_skip, reason).
        Catches: team members, agents, vendors, lenders, industry pros,
        existing clients, bad data, personal/sphere contacts.

        The reason string is logged so we always know WHY a lead was skipped.
        """
        # 1. FUB user email match (loaded from /v1/users on startup)
        if self._team_emails:
            for e in (lead.emails or []):
                if e and e.lower().strip() in self._team_emails:
                    return True, "fub_user_email"

        # 2. FUB user name match
        if self._team_names and lead.full_name:
            normalized = " ".join(lead.full_name.lower().split())
            if normalized in self._team_names:
                return True, "fub_user_name"

        # 3. Email LOCAL part (before @) — pro indicators or system addresses
        for e in (lead.emails or []):
            if not e:
                continue
            local = e.lower().split("@", 1)[0]
            # Exact match (e.g. "info@", "noreply@")
            if local in self._SKIP_EMAIL_LOCAL_EXACT:
                return True, f"email_local:{local}"
            # Substring match (e.g. "realtor.audrey", "rob_agent")
            for kw in self._SKIP_EMAIL_LOCAL_CONTAINS:
                if kw in local:
                    return True, f"email_local:{kw}"

        # 4. Source — exact match against the SKIP set
        source_lower = (lead.source or "").lower().strip()
        if source_lower in self._SKIP_SOURCES_EXACT:
            return True, f"source:{source_lower}"
        # Source — substring match (specific multi-word phrases only)
        for kw in self._SKIP_SOURCES_CONTAINS:
            if kw in source_lower:
                return True, f"source_phrase:{kw.strip()}"

        # 5. Stage — existing client / closed
        stage_lower = (lead.stage or "").lower().strip()
        if stage_lower in self._SKIP_STAGES:
            return True, f"stage:{stage_lower}"

        # 6. Tags — exact match or structured pattern
        tags_lower = [(t or "").lower().strip() for t in (lead.tags or [])]
        for t in tags_lower:
            if t in self._SKIP_TAGS_EXACT:
                return True, f"tag:{t}"
            for p in self._SKIP_TAG_PATTERNS:
                if p in t:
                    return True, f"tag_pattern:{p}"

        return False, ""

    def _is_team_member(self, lead) -> bool:
        """
        Backward-compat shim for any code still calling _is_team_member.
        New code should use _should_skip_for_role for the reason string.
        """
        skip, _ = self._should_skip_for_role(lead)
        return skip

    def reset_daily(self):
        """Reset counters for a new day. Persists across days: history + cooldowns."""
        self.texts_sent_today = 0
        self.contacted_today = set()
        self.template_history = []
        self.voice_calls_today = 0
        self.voice_called_ids = set()
        self._state_date = datetime.now().strftime("%Y-%m-%d")
        # voice_call_history and cooldown_until persist across days
        self._save_state()
        logger.info("Daily counters reset")

    # ── Persistent State ─────────────────────────────────

    def _load_state(self):
        """
        Load contact_state.json if it exists. If the saved date is today,
        restore everything. If the saved date is older, reset the daily
        fields but preserve voice_call_history and cooldown_until (those
        are multi-day records).
        """
        if not CONTACT_STATE_PATH.exists():
            logger.info("No prior contact_state.json — starting fresh")
            return

        try:
            with open(CONTACT_STATE_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            logger.warning(f"Could not load contact_state.json: {e}")
            return

        today = datetime.now().strftime("%Y-%m-%d")
        saved_date = data.get("date", "")

        # voice_call_history, cooldown_until, and list_offsets persist across days
        vch = data.get("voice_call_history", {}) or {}
        self.voice_call_history = {
            int(k): datetime.fromisoformat(v) for k, v in vch.items()
        }
        self.cooldown_until = {
            int(k): v for k, v in (data.get("cooldown_until", {}) or {}).items()
        }
        self.list_offsets = data.get("list_offsets", {}) or {}

        if saved_date == today:
            # Restore today's counters
            self.contacted_today = set(int(x) for x in data.get("texted_today", []))
            self.voice_called_ids = set(int(x) for x in data.get("voice_called_today", []))
            self.texts_sent_today = len(self.contacted_today)
            self.voice_calls_today = len(self.voice_called_ids)
            self._state_date = today
            logger.info(
                f"Loaded contact state: {self.texts_sent_today} texted today, "
                f"{self.voice_calls_today} voice-called today, "
                f"{len(self.cooldown_until)} on cooldown"
            )
        else:
            # Date rolled over — carry yesterday's contacted IDs into a
            # 24-hour cooldown so we never text someone two days in a row.
            yesterday_texted = set(int(x) for x in data.get("texted_today", []))
            yesterday_called = set(int(x) for x in data.get("voice_called_today", []))
            carried = 0
            for lid in yesterday_texted | yesterday_called:
                if lid not in self.cooldown_until or not self._is_in_cooldown(lid):
                    self.cooldown_until[lid] = (
                        datetime.now() + timedelta(days=3)
                    ).isoformat()
                    carried += 1
            self._state_date = today
            logger.info(
                f"Contact state from {saved_date} loaded but it's now {today}, "
                f"resetting daily counters. Carried {carried} contacts into "
                f"24h cooldown. Total cooldowns: {len(self.cooldown_until)}."
            )
            self._save_state()  # write the cleared state immediately

    def _save_state(self):
        """Atomic write of contact_state.json."""
        try:
            CONTACT_STATE_PATH.parent.mkdir(exist_ok=True)
            data = {
                "date": self._state_date,
                "texted_today": sorted(self.contacted_today),
                "voice_called_today": sorted(self.voice_called_ids),
                "voice_call_history": {
                    str(k): v.isoformat() for k, v in self.voice_call_history.items()
                },
                "cooldown_until": {str(k): v for k, v in self.cooldown_until.items()},
                "list_offsets": self.list_offsets,
            }
            tmp = CONTACT_STATE_PATH.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
            os.replace(tmp, CONTACT_STATE_PATH)
        except Exception as e:
            logger.error(f"Could not save contact_state.json: {e}")

    def set_cooldown(self, lead_id: int, days: int, reason: str = ""):
        """Mark a lead as off-limits until N days from now."""
        until = (datetime.now() + timedelta(days=days)).isoformat()
        self.cooldown_until[lead_id] = until
        self._save_state()
        logger.info(f"Cooldown set on lead {lead_id} for {days}d ({reason})")

    def _is_in_cooldown(self, lead_id: int) -> bool:
        """Is this lead currently in a multi-day cooldown?"""
        until = self.cooldown_until.get(lead_id)
        if not until:
            return False
        try:
            return datetime.fromisoformat(until) > datetime.now()
        except (ValueError, TypeError):
            return False

    # ── List Rotation (offset tracking) ───────────────────

    def get_list_offset(self, list_name: str) -> int:
        """Current pagination offset for a smart list."""
        return self.list_offsets.get(list_name, 0)

    def advance_list_offset(self, list_name: str, batch_size: int, returned_count: int):
        """
        Move the offset forward after a fetch. If the API returned fewer
        than batch_size results we've hit the end — wrap to 0.
        """
        if returned_count < batch_size:
            self.list_offsets[list_name] = 0
            logger.info(f"List '{list_name}' wrapped to offset 0 (end of list)")
        else:
            self.list_offsets[list_name] = self.list_offsets.get(list_name, 0) + batch_size
        self._save_state()

    # ── Core Decision: Should We Text This Lead? ─────────

    def evaluate_lead(self, lead: Lead) -> Optional[TextMessage]:
        """
        Run the full decision pipeline on a lead.
        Returns a TextMessage if we should text, None if we should skip.
        """
        # Budget check
        if self.texts_sent_today >= DAILY_TEXT_LIMIT:
            logger.info("Daily text limit reached")
            return None

        # Already texted today (1/day default rule)
        if lead.id in self.contacted_today:
            logger.info(f"Skipping {lead.full_name}: already texted today")
            return None

        # Voice + text exclusivity per day — already voice-called means no text today
        if lead.id in self.voice_called_ids:
            logger.info(f"Skipping {lead.full_name}: already voice-called today")
            return None

        # Multi-day cooldown (set after 'not_interested', 'has_agent', etc.)
        if self._is_in_cooldown(lead.id):
            logger.info(f"Skipping {lead.full_name}: on cooldown until {self.cooldown_until.get(lead.id)}")
            return None

        # Comprehensive role-based skip (team, agents, vendors, lenders,
        # industry pros, existing clients, bad data, personal/sphere)
        skip_role, role_reason = self._should_skip_for_role(lead)
        if skip_role:
            logger.info(f"Skipping {lead.full_name}: {role_reason}")
            return None

        # Skip rules (the ONLY reasons to skip)
        skip, reason = should_skip(lead.__dict__ if not hasattr(lead, 'get') else lead)
        if skip:
            logger.debug(f"Skipping {lead.full_name}: {reason}")
            return None

        # Must have a textable phone
        phone = lead.best_phone
        if not phone:
            logger.debug(f"Skipping {lead.full_name}: no textable phone")
            return None

        # Determine approach + SYSTEM_BRAIN category + intro
        cat_code = lead.category
        cat = system_brain.category(cat_code)
        approach = cat.text_approach or lead.approach
        intro = get_intro(lead.source)

        # Tone override — "curiosity" forces soft/curiosity style on all texts
        # (great for Sundays or low-pressure days)
        if TONE_OVERRIDE == "curiosity":
            # Keep buyer templates for buyers, but swap everything else to curiosity
            if approach not in ("buyer_active", "buyer_saved", "buyer_new", "sphere_touch"):
                approach = "curiosity"

        # Select template (with rotation), biased by SYSTEM_BRAIN category
        template_id = self._select_template(approach, lead)

        return TextMessage(
            lead=lead,
            message="",  # Will be filled by message composer
            intro=intro,
            approach=approach,
            template_id=template_id,
        )

    def _should_skip_fub_check(self, contact_data: dict) -> tuple[bool, str]:
        """
        Check skip rules against raw FUB contact data.
        Wraps the config.should_skip with the right data format.
        """
        return should_skip(contact_data)

    # ── Template Selection with Rotation ─────────────────

    def _select_template(self, approach: str, lead: Lead) -> str:
        """
        Pick a template ID based on approach + rotation rules.
        Never send the same style back-to-back.
        """
        templates = TEMPLATE_MAP.get(approach, TEMPLATE_MAP["hospitality_intro"])

        # Filter out recently used templates
        available = [t for t in templates if t not in self.template_history[-3:]]
        if not available:
            available = templates  # reset if all used recently

        chosen = random.choice(available)
        self.template_history.append(chosen)

        # Keep history manageable
        if len(self.template_history) > 20:
            self.template_history = self.template_history[-10:]

        return chosen

    def record_sent(self, lead_id: int):
        """Record that we texted this lead."""
        self.texts_sent_today += 1
        self.contacted_today.add(lead_id)
        self._save_state()

    # ── Channel Decision (SYSTEM_BRAIN.md master tree) ───

    def decide_channel(
        self,
        lead: Lead,
        *,
        is_fresh_inquiry: bool = False,
        voice_available: bool = True,
    ) -> str:
        """
        Run the SYSTEM_BRAIN.md channel decision tree, layered with the
        engine's runtime budget + cooldown checks. Returns one of:

          'skip'  — do not contact (any reason: cooldown, role, exhausted)
          'call'  — voice-first
          'text'  — text-first
          'both'  — call now, text in parallel as backup

        This is the single entry point main.py should use to decide what
        to do with a lead.
        """
        # Hard skips first
        if self._is_in_cooldown(lead.id):
            return "skip"
        if lead.id in self.contacted_today:
            return "skip"
        if lead.id in self.voice_called_ids:
            return "skip"
        skip_role, _ = self._should_skip_for_role(lead)
        if skip_role:
            return "skip"
        skip, _ = should_skip(lead.__dict__ if not hasattr(lead, "get") else lead)
        if skip:
            return "skip"
        if not lead.best_phone:
            return "skip"

        # Budget gating
        text_exhausted = self.texts_sent_today >= DAILY_TEXT_LIMIT
        voice_exhausted = (
            not voice_available or self.voice_calls_today >= VOICE_DAILY_CALL_LIMIT
        )
        if text_exhausted and voice_exhausted:
            return "skip"

        # ── AGENT_MODE toggle ────────────────────────────
        # "text_only"  → force every lead to text, never call
        # "call_only"  → force every lead to call, never text
        # "both"       → let SYSTEM_BRAIN decide (default)
        if AGENT_MODE == "text_only":
            return "text" if not text_exhausted else "skip"
        if AGENT_MODE == "call_only":
            return "call" if not voice_exhausted else "skip"

        # Pull SYSTEM_BRAIN preference (AGENT_MODE == "both")
        choice = system_brain.decide_channel(
            lead,
            is_fresh_inquiry=is_fresh_inquiry,
            voice_available=not voice_exhausted,
        )

        # Downgrade if the preferred channel's budget is gone
        if choice == "call" and voice_exhausted:
            choice = "text"
        if choice == "text" and text_exhausted:
            choice = "call" if not voice_exhausted else "skip"
        if choice == "both":
            if voice_exhausted and text_exhausted:
                return "skip"
            if voice_exhausted:
                choice = "text"
            elif text_exhausted:
                choice = "call"

        return choice

    # ── Voice Call Decisions ─────────────────────────────

    def record_voice_call(self, lead_id: int):
        """Record that we placed a voice call to this lead."""
        self.voice_calls_today += 1
        self.voice_called_ids.add(lead_id)
        self.voice_call_history[lead_id] = datetime.now()
        self._save_state()

    def _was_called_recently(self, lead_id: int, hours: int = 24) -> bool:
        """Did we voice-call this lead within the last `hours` hours?"""
        last = self.voice_call_history.get(lead_id)
        if not last:
            return False
        return (datetime.now() - last) < timedelta(hours=hours)

    def should_voice_call_first_touch(self, lead: Lead, is_fresh_inquiry: bool = False) -> bool:
        """
        Hot-lead voice-first rule.
        Returns True if this is a fresh inquiry that should be called instead
        of texted on the first touch.

        is_fresh_inquiry: caller (typically `_prospect_cycle`) sets this True when
        the lead was pulled from a list whose filter already proves it's a fresh
        inquiry — e.g. FUB filter `lastActivity=inquiry`. We trust that filter
        rather than re-checking lead.last_activity (which is a timestamp string,
        not an activity type, and would never match a substring like "inquiry").
        """
        if not VOICE_HOT_LEAD_FIRST_TOUCH:
            return False
        if self.voice_calls_today >= VOICE_DAILY_CALL_LIMIT:
            return False

        # Skip rules apply (DNC, bad number, team member, no phone)
        skip, _ = should_skip(lead.__dict__ if not hasattr(lead, 'get') else lead)
        if skip:
            return False
        if not lead.best_phone:
            return False

        # Comprehensive role-based skip (team, vendors, lenders, industry pros,
        # existing clients, bad data, personal/sphere)
        skip_role, role_reason = self._should_skip_for_role(lead)
        if skip_role:
            logger.debug(f"Voice skip {lead.full_name}: {role_reason}")
            return False

        # Already touched today → don't double-dip
        if lead.id in self.contacted_today:
            return False
        if lead.id in self.voice_called_ids:
            return False
        if self._was_called_recently(lead.id):
            return False

        # Multi-day cooldown
        if self._is_in_cooldown(lead.id):
            return False

        # Caller said this lead came from a fresh-inquiry list — trust it
        if is_fresh_inquiry:
            return True

        # Fallback heuristic: tagged as actively browsing
        tags_lower = [t.lower() for t in lead.tags]
        if any("active on" in t for t in tags_lower):
            return True

        return False

    def should_voice_fallback(self, lead: Lead, unanswered_text_count: int) -> bool:
        """
        Text-fallback voice rule.
        Call leads who've ignored N texts. Caller passes the unanswered count
        from the conversation manager.
        """
        if self.voice_calls_today >= VOICE_DAILY_CALL_LIMIT:
            return False
        if unanswered_text_count < VOICE_FALLBACK_AFTER_N_TEXTS:
            return False

        skip, _ = should_skip(lead.__dict__ if not hasattr(lead, 'get') else lead)
        if skip:
            return False
        if not lead.best_phone:
            return False
        skip_role, role_reason = self._should_skip_for_role(lead)
        if skip_role:
            logger.debug(f"Voice fallback skip {lead.full_name}: {role_reason}")
            return False
        if lead.id in self.voice_called_ids:
            return False
        if self._was_called_recently(lead.id):
            return False
        if self._is_in_cooldown(lead.id):
            return False

        return True

    # ── Priority Sorting ─────────────────────────────────

    def prioritize_leads(self, leads: list[Lead]) -> list[Lead]:
        """
        Sort leads by priority within a list.
        Inquiry-First Rule: contacts with Last Activity = "Inquiry" go first.
        """
        def priority_score(lead: Lead) -> int:
            score = 0

            # Inquiry = highest priority
            if lead.last_activity and "inquiry" in lead.last_activity.lower():
                score += 100

            # Homebot highly-likely-to-sell tags
            if any("highly-likely" in t.lower() or "likely to sell" in t.lower()
                   for t in lead.tags):
                score += 80

            # Has a street address (better personalization)
            if lead.street_name:
                score += 20

            # Has AI summary (more context)
            if lead.ai_summary:
                score += 10

            # Has price info
            if lead.price:
                score += 10

            return -score  # negative for descending sort

        return sorted(leads, key=priority_score)

    # ── Time Block Logic ─────────────────────────────────

    def get_current_time_block(self) -> Optional[str]:
        """Which time block are we in right now?"""
        from pytz import timezone as tz
        now = datetime.now(tz("US/Mountain"))
        hour = now.hour

        for block_name, (start, end) in TIME_BLOCKS.items():
            if start <= hour < end:
                return block_name
        return None

    def get_lists_for_current_block(self) -> list[dict]:
        """Get which priority lists should be worked right now."""
        current_block = self.get_current_time_block()
        if not current_block:
            return []

        return [pl for pl in PRIORITY_LISTS
                if pl.get("time_block") == current_block]

    # ── Personalization Signal Extraction ────────────────

    def extract_personalization(self, lead: Lead) -> dict:
        """
        Pull all available personalization signals from a lead.
        The message composer uses these to craft the perfect text and
        the voice agent uses them to build the ElevenLabs payload.
        """
        # SYSTEM_BRAIN.md classification + intelligence block
        cat_code = lead.category
        cat = system_brain.category(cat_code)
        intel = system_brain.extract_intelligence(lead)

        signals = {
            "name": lead.first_name or "there",
            "street": lead.street_name or "",
            "source": lead.source or "",
            "intro": get_intro(lead.source),
            "intro_type": system_brain.intro_type(lead.source),
            "approach": cat.text_approach or lead.approach,
            "ai_summary": lead.ai_summary or "",
            "tags": lead.tags,
            "stage": lead.stage or "",
            "timeframe": lead.timeframe or "",
            "price": lead.price,
            "last_activity": lead.last_activity or "",
            "has_deals": len(lead.deals) > 0,
            "city": lead.city or "",
            # SYSTEM_BRAIN category + per-category metadata
            "category": cat_code,
            "category_name": cat.name,
            "call_approach": cat.call_approach,
            "channel_preference": cat.channel_preference,
            "urgency": cat.urgency,
            "do_not_mention": list(cat.do_not_mention),
            # SYSTEM_BRAIN "intelligence" block
            "intelligence": intel,
            "key_detail": intel["key_detail"],
            "homebot_flag": intel["homebot_flag"],
            "missed_call": intel["missed_call"],
            "voicemail": intel["voicemail"],
            "deal_history": intel["deal_history"],
        }

        # Extract motivation from tags
        motivations = []
        for tag in lead.tags:
            tag_lower = tag.lower()
            if "downsiz" in tag_lower:
                motivations.append("downsizing")
            elif "relocat" in tag_lower:
                motivations.append("relocating")
            elif "divorce" in tag_lower:
                motivations.append("life_change")
            elif "probate" in tag_lower:
                motivations.append("probate")
            elif "off-market" in tag_lower or "off market" in tag_lower:
                motivations.append("off_market")
            elif "cash" in tag_lower:
                motivations.append("cash_buyer_interest")
        signals["motivations"] = motivations

        # Determine if they were previously contacted
        signals["never_texted"] = not any(
            "text" in (lead.last_activity or "").lower()
            for _ in [1]  # check last activity
        )

        # Determine lead type (seller, buyer, active browser, past client)
        tags_lower = [t.lower() for t in lead.tags]
        stage_lower = (lead.stage or "").lower()
        if any("buyer" in t or "buy" in t for t in tags_lower) or "buyer" in stage_lower:
            signals["lead_type"] = "buyer"
        elif any("active on" in t for t in tags_lower):
            signals["lead_type"] = "active_browser"
        elif "past client" in stage_lower or "closed" in stage_lower:
            signals["lead_type"] = "past_client"
        else:
            signals["lead_type"] = "seller"

        return signals


# ── Template ID Registry ─────────────────────────────────
# Maps approach → list of template IDs the composer knows about
TEMPLATE_MAP = {
    "hospitality_intro": [
        "hospitality_seller_intro",
        "dropped_the_ball",
        "selling_or_nah",
        "no_sales_pitch",
        # New pattern interrupt one-liners
        "random_question",
        "honest_opinion",
        "not_bothering",
        "quick_favor",
        "weird_text",
        "still_in_place",
        "ship_sailed_oneliner",
        "hows_it_treating_you",
    ],
    "curiosity": [
        "curiosity_numbers_surprise",
        "curiosity_right_number",
        "curiosity_whats_worth",
        "curiosity_market_crazy",
        "curiosity_homes_moving",
    ],
    "soft_checkin": [
        "on_hold_personalized",
        "long_term_nurture",
    ],
    "sphere_touch": [
        "past_client_sphere",
    ],
    "fresh_inquiry": [
        "hospitality_seller_intro",
        "did_you_sell",
        "selling_or_nah",
        "random_question",
        "honest_opinion",
        "weird_text",
    ],
    "high_urgency": [
        "curiosity_numbers_surprise",
        "curiosity_homes_moving",
        "did_you_sell",
        "ship_sailed_oneliner",
        "still_in_place",
    ],
    "downsizing": [
        "downsizing_motivation",
        "curiosity_whats_worth",
    ],
    "relocating": [
        "curiosity_right_number",
        "long_term_nurture",
    ],
    "competitive": [
        "someone_else_help",
        "did_you_sell",
    ],
    "voicemail_reference": [
        "voicemail_missed_call",
    ],
    "off_market": [
        "off_market_cash_buyer",
    ],
    # ── Buyer / Active Browser Templates ──
    "buyer_active": [
        "buyer_active_browse",
        "buyer_showing_push",
        "buyer_lets_schedule",
        "buyer_in_person",
        "buyer_quick_tour",
        "buyer_what_youre_after",
        "buyer_market_moving",
        "buyer_no_pressure_tour",
    ],
    "buyer_saved": [
        "buyer_saved_property",
        "buyer_saved_punch",
        "buyer_showing_push",
        "buyer_lets_schedule",
        "buyer_in_person",
    ],
    "buyer_new": [
        "buyer_lets_schedule",
        "buyer_what_youre_after",
        "buyer_active_browse",
    ],
}
