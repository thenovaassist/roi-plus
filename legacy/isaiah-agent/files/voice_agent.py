"""
Voice Agent — ElevenLabs Conversational AI outbound calling via Twilio.

Thin wrapper around two REST endpoints:
  POST /v1/convai/twilio/outbound-call    → place a call
  GET  /v1/convai/conversations/{id}      → fetch transcript / status

The Python daemon never touches audio. ElevenLabs handles voice, STT, LLM,
TTS, and call control end-to-end. We just hand it a phone number and some
dynamic variables, and later read back what happened.
"""
import re
import logging
from typing import Optional

import httpx

from config import (
    ELEVENLABS_API_KEY,
    ELEVENLABS_AGENT_ID,
    ELEVENLABS_PHONE_NUMBER_ID,
    get_intro,
)
from models import Lead
import system_brain

logger = logging.getLogger(__name__)

BASE_URL = "https://api.elevenlabs.io/v1/convai"
OUTBOUND_CALL_URL = f"{BASE_URL}/twilio/outbound-call"
CONVERSATION_URL = f"{BASE_URL}/conversations/{{conversation_id}}"


def to_e164(raw: str, default_country_code: str = "1") -> Optional[str]:
    """
    Normalize a freeform phone number to E.164 (e.g. +19159743632).
    Returns None if there aren't enough digits to be a valid number.
    """
    if not raw:
        return None
    digits = re.sub(r"\D", "", raw)
    if not digits:
        return None
    # If it already starts with the country code and has 11 digits, use as-is
    if len(digits) == 11 and digits.startswith(default_country_code):
        return f"+{digits}"
    # 10-digit US number → prepend country code
    if len(digits) == 10:
        return f"+{default_country_code}{digits}"
    # Already has more digits — assume international, prepend +
    if len(digits) > 11:
        return f"+{digits}"
    return None


class VoiceAgentError(Exception):
    """Raised when the ElevenLabs API rejects a call or returns an error."""


class VoiceAgent:
    """Wrapper around ElevenLabs Conversational AI outbound calling."""

    def __init__(self):
        if not ELEVENLABS_API_KEY or ELEVENLABS_API_KEY.startswith("YOUR_"):
            raise VoiceAgentError(
                "ELEVENLABS_API_KEY is not set in .env — voice calling disabled"
            )
        if not ELEVENLABS_AGENT_ID or ELEVENLABS_AGENT_ID.startswith("YOUR_"):
            raise VoiceAgentError(
                "ELEVENLABS_AGENT_ID is not set in .env — voice calling disabled"
            )
        if not ELEVENLABS_PHONE_NUMBER_ID or ELEVENLABS_PHONE_NUMBER_ID.startswith("YOUR_"):
            raise VoiceAgentError(
                "ELEVENLABS_PHONE_NUMBER_ID is not set in .env — "
                "import a Twilio number into ElevenLabs first"
            )
        self.api_key = ELEVENLABS_API_KEY
        self.agent_id = ELEVENLABS_AGENT_ID
        self.phone_number_id = ELEVENLABS_PHONE_NUMBER_ID
        self._headers = {
            "xi-api-key": self.api_key,
            "Content-Type": "application/json",
        }

    # ── Outbound Calls ───────────────────────────────────

    async def place_call(
        self,
        lead: Lead,
        personalization: dict,
        reason: str,
    ) -> dict:
        """
        Dial the lead via ElevenLabs + Twilio.

        Returns: { conversation_id, call_sid, success }
        Raises: VoiceAgentError on bad phone, API error, etc.
        """
        phone = lead.best_phone
        if not phone:
            raise VoiceAgentError(f"Lead {lead.id} has no textable phone")

        to_number = to_e164(phone.number)
        if not to_number:
            raise VoiceAgentError(
                f"Lead {lead.id} phone '{phone.number}' could not be normalized to E.164"
            )

        dynamic_vars = self._build_dynamic_variables(lead, personalization, reason)

        return await self.place_call_raw(
            to_number=to_number,
            dynamic_variables=dynamic_vars,
        )

    async def place_call_raw(
        self,
        to_number: str,
        dynamic_variables: Optional[dict] = None,
    ) -> dict:
        """Low-level call placement — used by `place_call` and by manual smoke tests."""
        payload = {
            "agent_id": self.agent_id,
            "agent_phone_number_id": self.phone_number_id,
            "to_number": to_number,
        }
        if dynamic_variables:
            payload["conversation_initiation_client_data"] = {
                "dynamic_variables": dynamic_variables,
            }

        logger.info(f"Placing voice call to {to_number} via ElevenLabs")
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    OUTBOUND_CALL_URL,
                    headers=self._headers,
                    json=payload,
                )
        except httpx.HTTPError as e:
            raise VoiceAgentError(f"HTTP error placing call: {e}") from e

        if resp.status_code >= 400:
            raise VoiceAgentError(
                f"ElevenLabs API error {resp.status_code}: {resp.text}"
            )

        data = resp.json()
        return {
            "conversation_id": data.get("conversation_id"),
            "call_sid": data.get("callSid") or data.get("call_sid"),
            "success": data.get("success", True),
            "raw": data,
        }

    # ── Conversation Lookup ──────────────────────────────

    async def get_conversation(self, conversation_id: str) -> dict:
        """
        Fetch the conversation record after a call.
        Returns the full ElevenLabs conversation object including:
          - status: "processing" | "done" | "failed"
          - transcript: list of { role, message } turns
          - metadata: call duration, etc.
        """
        url = CONVERSATION_URL.format(conversation_id=conversation_id)
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.get(url, headers=self._headers)
        except httpx.HTTPError as e:
            raise VoiceAgentError(f"HTTP error fetching conversation: {e}") from e

        if resp.status_code >= 400:
            raise VoiceAgentError(
                f"ElevenLabs API error {resp.status_code}: {resp.text}"
            )
        return resp.json()

    @staticmethod
    def transcript_text(conversation: dict) -> str:
        """Flatten an ElevenLabs conversation transcript into readable text."""
        transcript = conversation.get("transcript") or []
        lines = []
        for turn in transcript:
            role = turn.get("role", "?")
            msg = turn.get("message") or turn.get("text") or ""
            if msg:
                lines.append(f"{role.upper()}: {msg}")
        return "\n".join(lines)

    # ── Helpers ──────────────────────────────────────────

    def _build_dynamic_variables(
        self,
        lead: Lead,
        personalization: dict,
        reason: str,
    ) -> dict:
        """
        Build the SYSTEM_BRAIN.md structured call payload that the
        ElevenLabs agent receives at the start of the call.

        The payload mirrors the schema in SYSTEM_BRAIN.md "ELEVENLABS
        CALL CONTEXT PAYLOAD" so the voice agent has the entire profile
        of the contact, the per-category instructions block, and the
        intelligence block needed to personalize the conversation end
        to end. Backwards-compat aliases (lead_name, intro, street, etc.)
        are kept at the top level for any existing ElevenLabs prompt
        templates that reference them by flat name.
        """
        intel = personalization.get("intelligence") or system_brain.extract_intelligence(lead)
        cat_code = personalization.get("category") or lead.category
        cat = system_brain.category(cat_code)
        instructions = system_brain.build_call_instructions(lead, personalization)
        intro_text = personalization.get("intro") or get_intro(lead.source)
        street = personalization.get("street") or lead.street_name or ""

        phone = lead.best_phone
        phone_number = phone.number if phone else ""
        phone_type = (phone.type if phone else "") or ""
        name = personalization.get("name") or lead.first_name or "there"
        email = (lead.emails or [""])[0] if lead.emails else ""
        source_raw = personalization.get("source") or lead.source or ""
        source_it = personalization.get("intro_type") or system_brain.intro_type(lead.source)
        stage = personalization.get("stage") or lead.stage or ""

        # ElevenLabs dynamic_variables MUST be flat (str/int/float/bool).
        # Nested dicts cause a 422. We flatten everything with underscore
        # prefixes so the system prompt references {{contact_name}},
        # {{instructions_opening}}, etc.
        return {
            # Contact
            "lead_name": name,
            "lead_full_name": lead.full_name,
            "contact_name": name,
            "contact_full_name": lead.full_name,
            "contact_phone": phone_number,
            "contact_phone_type": phone_type,
            "contact_address": getattr(lead, "address", "") or "",
            "contact_street_name": street,
            "contact_email": email,
            # Source
            "source": source_raw,
            "source_intro_type": source_it,
            "source_intro_text": intro_text,
            "intro": intro_text,
            # Status
            "category": cat_code,
            "category_name": cat.name,
            "stage": stage,
            "call_approach": cat.call_approach,
            # Intelligence
            "ai_summary": intel.get("ai_summary", ""),
            "motivation": intel.get("motivation", "none"),
            "price_expectation": str(intel.get("price_expectation") or ""),
            "timeframe": str(intel.get("timeframe") or ""),
            "deal_history": intel.get("deal_history", "none"),
            "deal_amount": str(intel.get("deal_amount") or ""),
            "homebot_flag": intel.get("homebot_flag", "none"),
            "missed_call": str(bool(intel.get("missed_call"))),
            "voicemail": str(bool(intel.get("voicemail"))),
            "text_count": intel.get("text_count", 0),
            "call_count": intel.get("call_count", 0),
            "last_communication": intel.get("last_communication", ""),
            "last_text_content": personalization.get("last_text_content", ""),
            "key_detail": intel.get("key_detail", ""),
            # Instructions
            "instructions_opening": instructions["opening"],
            "instructions_key_question": instructions["key_question"],
            "instructions_appointment_angle": instructions["appointment_angle"],
            "instructions_objection_prep": instructions["objection_prep"],
            "instructions_do_not_mention": ", ".join(instructions["do_not_mention"]),
            "urgency_level": instructions["urgency_level"],
            # General
            "street": street,
            "city": personalization.get("city") or lead.city or "",
            "lead_type": personalization.get("lead_type", "seller"),
            "motivations": ", ".join(intel.get("motivations_all") or []),
            "reason": reason,
        }
