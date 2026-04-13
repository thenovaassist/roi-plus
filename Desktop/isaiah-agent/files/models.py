"""
Data models for the prospecting agent.
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

import system_brain


@dataclass
class Phone:
    number: str
    type: str = "mobile"       # mobile, home, work
    is_bad: bool = False
    is_dnc: bool = False

    @property
    def is_textable(self) -> bool:
        return not self.is_bad and not self.is_dnc


@dataclass
class Lead:
    """A contact from FUB with all the info we need to decide + personalize."""
    id: int
    first_name: str
    last_name: str = ""
    source: str = ""
    stage: str = ""
    phones: list[Phone] = field(default_factory=list)
    emails: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    address: str = ""
    street_name: str = ""
    city: str = ""
    price: Optional[float] = None
    last_activity: Optional[str] = None
    last_activity_date: Optional[datetime] = None
    last_communication_date: Optional[datetime] = None
    ai_summary: str = ""
    notes: str = ""
    deals: list[dict] = field(default_factory=list)
    custom_fields: dict = field(default_factory=dict)
    timeframe: str = ""
    assigned_agent: str = ""
    created_at: Optional[datetime] = None

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def best_phone(self) -> Optional[Phone]:
        """Return the best phone to text — prefer mobile, then home."""
        for phone in self.phones:
            if phone.is_textable and phone.type == "mobile":
                return phone
        for phone in self.phones:
            if phone.is_textable:  # includes (home) — they're textable!
                return phone
        return None

    @property
    def is_zillow(self) -> bool:
        return "zillow" in (self.source or "").lower()

    @property
    def category(self) -> str:
        """
        SYSTEM_BRAIN.md status category code (A–L). Routed through
        system_brain.classify_category so the document and the runtime
        agree on every classification rule.
        """
        return system_brain.classify_category(self)

    @property
    def category_name(self) -> str:
        """Human-readable name of the SYSTEM_BRAIN category."""
        return system_brain.category(self.category).name

    @property
    def approach(self) -> str:
        """
        Determine the messaging approach based on stage/tags.

        Routes buyers to buyer templates so they get "lets get you on the
        schedule looking at homes" instead of "still thinking about selling?"
        Buyer detection happens FIRST so it overrides generic seller defaults
        when there are explicit buyer signals.
        """
        stage_lower = self.stage.lower() if self.stage else ""
        tags_lower = [t.lower() for t in self.tags]
        joined_tags = " | ".join(tags_lower)

        # ── DNC / decline / on-hold / past client (highest priority) ──
        if "not interested" in tags_lower or "not interested" in stage_lower:
            return "curiosity"
        if "declined to sell" in tags_lower or "declined" in stage_lower:
            return "curiosity"
        if "on hold" in tags_lower or "on hold" in stage_lower:
            return "soft_checkin"
        if "past client" in stage_lower or "closed" in stage_lower:
            return "sphere_touch"

        # ── BUYER DETECTION (NEW) ──
        # Check explicit buyer signals from RealtyCom, Zillow, Structurely.
        # If ANY of these are present, treat the lead as a buyer.
        has_saved_property = any(
            sig in joined_tags
            for sig in (
                "realtycomsavedsearch", "savedsearch", "saved property",
                "appsavedproperty", "saved_property",
            )
        )
        has_property_tour = any(
            sig in joined_tags
            for sig in (
                "zillow property tour", "zillow real time tour",
                "zillow real-time tour", "property tour",
                "appviewedproperty", "viewed property",
            )
        )
        likely_mortgage = "likely mortgage" in joined_tags
        explicit_buyer = any(
            sig in joined_tags
            for sig in (
                "realtycombuyer", "realtycombuyinfo",
                "buyer text agent", "bbhst", "buyer-active",
                "lead type: buyer", "lead type:buyer",
                "active buyer", "zillow reengaged buyer",
            )
        )
        active_browser = any(
            sig in joined_tags for sig in ("active on the site", "active on site")
        )
        is_buyer_stage = "buyer" in stage_lower

        # Hot buyer: high intent — saved property OR did a tour OR mortgage-ready
        if has_saved_property or has_property_tour or likely_mortgage:
            return "buyer_saved" if has_saved_property else "buyer_active"

        # Explicit buyer flag from any source
        if explicit_buyer or is_buyer_stage:
            return "buyer_active"

        # Active browser without explicit buyer flag — treat as buyer
        if active_browser:
            return "buyer_active"

        # ── SELLER signals ──
        if any("likely" in t and "sell" in t for t in tags_lower):
            return "high_urgency"
        if any("downsiz" in t for t in tags_lower):
            return "downsizing"
        if any("relocat" in t for t in tags_lower):
            return "relocating"
        if self.last_activity and "inquiry" in self.last_activity.lower():
            return "fresh_inquiry"
        return "hospitality_intro"

    @classmethod
    def from_fub(cls, data: dict) -> "Lead":
        """Parse a FUB API contact into a Lead object."""
        phones = []
        for p in data.get("phones", []):
            if isinstance(p, dict):
                phones.append(Phone(
                    number=p.get("value", ""),
                    type=p.get("type", "mobile").lower(),
                    is_bad=p.get("isBad", False),
                    is_dnc=p.get("isDnc", False),
                ))

        emails = []
        for e in data.get("emails", []):
            if isinstance(e, dict):
                emails.append(e.get("value", ""))
            else:
                emails.append(str(e))

        tags = []
        for t in data.get("tags", []):
            if isinstance(t, dict):
                tags.append(t.get("name", ""))
            else:
                tags.append(str(t))

        # Extract street name from address
        address = data.get("streetAddress", "") or data.get("address", "") or ""
        street_name = ""
        if address:
            # Try to extract just the street name (remove house number)
            parts = address.split()
            if len(parts) > 1 and parts[0].isdigit():
                street_name = " ".join(parts[1:])
            else:
                street_name = address

        return cls(
            id=data.get("id", 0),
            first_name=data.get("firstName", "") or "",
            last_name=data.get("lastName", "") or "",
            source=data.get("source", "") or "",
            stage=data.get("stage", "") or "",
            phones=phones,
            emails=emails,
            tags=tags,
            address=address,
            street_name=street_name,
            city=data.get("city", "") or "",
            price=data.get("price"),
            last_activity=data.get("lastActivity", "") or "",
            ai_summary=data.get("aiSummary", "") or "",
            notes=data.get("notes", "") or "",
            timeframe=data.get("timeframe", "") or "",
            assigned_agent=data.get("assignedTo", "") or "",
            custom_fields=data.get("customFields", {}) or {},
        )


@dataclass
class TextMessage:
    """A text message to be sent."""
    lead: Lead
    message: str
    intro: str
    approach: str
    template_id: str = ""
    sent: bool = False
    sent_at: Optional[datetime] = None
    response: Optional[str] = None
    response_intent: Optional[str] = None


@dataclass
class DailyStats:
    """Track daily performance."""
    date: str = ""
    texts_sent: int = 0
    texts_by_list: dict = field(default_factory=dict)
    responses_received: int = 0
    appointments_booked: int = 0
    leads_skipped: int = 0
    skip_reasons: dict = field(default_factory=dict)
    errors: int = 0
    voice_calls_placed: int = 0
    voice_calls_completed: int = 0
    voice_appointments: int = 0
