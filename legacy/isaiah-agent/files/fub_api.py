"""
Follow Up Boss API Client.
Handles: pulling leads from smart lists, reading profiles, updating records.
Does NOT handle sending texts (FUB API only logs, doesn't send).
"""
import requests
import time
import logging
from typing import Optional
from config import FUB_API_KEY, FUB_API_URL
from models import Lead

logger = logging.getLogger(__name__)


class FUBClient:
    """Client for Follow Up Boss REST API."""

    def __init__(self):
        self.base_url = FUB_API_URL
        self.session = requests.Session()
        self.session.auth = (FUB_API_KEY, "")
        self.session.headers.update({
            "Content-Type": "application/json",
            "Accept": "application/json",
        })
        self._rate_limit_remaining = 120
        self._rate_limit_reset = 0

    def _request(self, method: str, endpoint: str, **kwargs) -> Optional[dict]:
        """Make an API request with rate limiting."""
        url = f"{self.base_url}/{endpoint}"

        # Respect rate limits
        if self._rate_limit_remaining < 5:
            wait = max(0, self._rate_limit_reset - time.time()) + 1
            logger.info(f"Rate limit approaching, waiting {wait:.0f}s")
            time.sleep(wait)

        try:
            resp = self.session.request(method, url, **kwargs)

            # Track rate limits
            self._rate_limit_remaining = int(
                resp.headers.get("X-Rate-Limit-Remaining", 120)
            )
            reset = resp.headers.get("X-Rate-Limit-Reset")
            if reset:
                self._rate_limit_reset = float(reset)

            if resp.status_code == 429:
                retry_after = int(resp.headers.get("Retry-After", 60))
                logger.warning(f"Rate limited. Waiting {retry_after}s")
                time.sleep(retry_after)
                return self._request(method, endpoint, **kwargs)

            resp.raise_for_status()
            return resp.json()

        except requests.exceptions.HTTPError as e:
            logger.error(f"FUB API error: {e} — {resp.text}")
            return None
        except Exception as e:
            logger.error(f"FUB request failed: {e}")
            return None

    # ── Lead Retrieval ───────────────────────────────────

    def get_me(self) -> Optional[dict]:
        """Get current user info — good for testing connection."""
        return self._request("GET", "me")

    def get_people(self, limit: int = 100, offset: int = 0,
                   sort: str = "-lastActivity", **filters) -> list[Lead]:
        """Fetch leads with filters."""
        params = {"limit": limit, "offset": offset, "sort": sort}
        params.update(filters)

        data = self._request("GET", "people", params=params)
        if not data or "people" not in data:
            return []

        return [Lead.from_fub(p) for p in data["people"]]

    def get_people_by_smart_list(self, smart_list_id: int,
                                  limit: int = 100, offset: int = 0) -> list[Lead]:
        """Fetch leads from a specific smart list."""
        params = {
            "smartListId": smart_list_id,
            "limit": limit,
            "offset": offset,
        }
        data = self._request("GET", "people", params=params)
        if not data or "people" not in data:
            return []

        return [Lead.from_fub(p) for p in data["people"]]

    def get_all_from_smart_list(self, smart_list_id: int) -> list[Lead]:
        """Fetch ALL leads from a smart list (handles pagination)."""
        all_leads = []
        offset = 0
        limit = 100

        while True:
            batch = self.get_people_by_smart_list(
                smart_list_id, limit=limit, offset=offset
            )
            if not batch:
                break
            all_leads.extend(batch)
            if len(batch) < limit:
                break
            offset += limit
            time.sleep(0.5)  # be nice to the API

        logger.info(f"Fetched {len(all_leads)} leads from smart list {smart_list_id}")
        return all_leads

    def get_person(self, person_id: int) -> Optional[Lead]:
        """Get a single contact's full profile."""
        data = self._request("GET", f"people/{person_id}")
        if not data:
            return None
        return Lead.from_fub(data)

    def search_people(self, query: str, limit: int = 25) -> list[Lead]:
        """Search for contacts by name, email, or phone."""
        params = {"q": query, "limit": limit}
        data = self._request("GET", "people", params=params)
        if not data or "people" not in data:
            return []
        return [Lead.from_fub(p) for p in data["people"]]

    # ── Lead Updates ─────────────────────────────────────

    def update_person(self, person_id: int, updates: dict) -> bool:
        """Update a contact's fields."""
        result = self._request("PUT", f"people/{person_id}", json=updates)
        return result is not None

    def add_tag(self, person_id: int, tag: str) -> bool:
        """
        Add a tag to a contact.
        FUB has no /people/{id}/tags endpoint — we have to fetch the current
        tags, append the new one, and PUT the merged list back.
        """
        current = self._request("GET", f"people/{person_id}")
        if not current:
            return False
        existing_tags = []
        for t in current.get("tags", []):
            if isinstance(t, dict):
                name = t.get("name", "")
            else:
                name = str(t)
            if name:
                existing_tags.append(name)
        if tag in existing_tags:
            return True  # already has it
        existing_tags.append(tag)
        result = self._request("PUT", f"people/{person_id}",
                               json={"tags": existing_tags})
        return result is not None

    def add_note(self, person_id: int, note: str) -> bool:
        """Add a note to a contact."""
        result = self._request("POST", "notes",
                               json={"personId": person_id, "body": note})
        return result is not None

    def log_text(self, person_id: int, message: str, phone: str) -> bool:
        """Log a text message to FUB (for record-keeping after browser sends it)."""
        result = self._request("POST", "textMessages", json={
            "personId": person_id,
            "message": message,
            "to": phone,
            "isIncoming": False,
        })
        return result is not None

    # ── Users / Agents on the Account ────────────────────

    def get_users(self) -> list[dict]:
        """
        Fetch all users (agents, brokers, lenders) on this FUB account.
        Used to build a skip set so we never text or call our own team.
        """
        data = self._request("GET", "users", params={"limit": 100})
        if not data or "users" not in data:
            return []
        return data["users"]

    # ── Smart Lists ──────────────────────────────────────

    def get_smart_lists(self) -> list[dict]:
        """Get all smart lists — useful for finding list IDs."""
        data = self._request("GET", "smartLists")
        if not data or "smartlists" not in data:
            return []
        return data["smartlists"]

    # ── Activity & History ───────────────────────────────

    def get_text_messages(self, person_id: int, limit: int = 20) -> list[dict]:
        """Get text message history for a contact."""
        params = {"personId": person_id, "limit": limit}
        data = self._request("GET", "textMessages", params=params)
        if not data or "textmessages" not in data:
            return []
        return data["textmessages"]

    def get_notes(self, person_id: int, limit: int = 10) -> list[dict]:
        """Get notes for a contact."""
        params = {"personId": person_id, "limit": limit}
        data = self._request("GET", "notes", params=params)
        if not data or "notes" not in data:
            return []
        return data["notes"]

    # ── Full Context Gathering (for reply handling) ─────

    def get_full_context(self, person_id: int) -> dict:
        """
        Pull everything we know about a contact — used before replying
        so the agent never sounds like a broken record.

        Returns a dict with: profile, text_history, notes (AI call
        summaries live here), deals, tags, ai_summary, colleague
        interactions, and a synthesized 'story' string.
        """
        profile = self._request("GET", f"people/{person_id}") or {}

        # Text message history (bodies may be hidden by API key perms)
        texts = self.get_text_messages(person_id, limit=30)

        # Notes — AI call summaries from Shilo/other tools live here
        notes = self.get_notes(person_id, limit=20)

        # Deals
        deals = profile.get("deals") or []

        # Tags
        raw_tags = profile.get("tags", [])
        tags = []
        for t in raw_tags:
            if isinstance(t, dict):
                tags.append(t.get("name", ""))
            else:
                tags.append(str(t))

        # AI Summary (FUB's built-in Smart Summary)
        ai_summary = profile.get("aiSummary", "") or ""

        # Who else on the team has interacted
        colleague_names = set()
        for text in texts:
            username = text.get("userName", "")
            if username and not text.get("isIncoming"):
                colleague_names.add(username)
        for note in notes:
            creator = note.get("createdByName", "") or note.get("userName", "")
            if creator:
                colleague_names.add(creator)

        # Synthesize call summaries from notes
        call_summaries = []
        for note in notes:
            body = (note.get("body") or "").strip()
            if not body:
                continue
            # Shilo AI and other tools put call summaries in notes
            body_lower = body.lower()
            if any(kw in body_lower for kw in (
                "call summary", "call transcript", "spoke with",
                "left voicemail", "no answer", "discussed",
                "appointment", "follow up", "callback",
                "smart summary", "ai summary",
            )):
                call_summaries.append({
                    "date": note.get("created", ""),
                    "by": note.get("createdByName", ""),
                    "body": body[:500],
                })
            elif len(body) > 50:
                # Longer notes are likely substantive — include them
                call_summaries.append({
                    "date": note.get("created", ""),
                    "by": note.get("createdByName", ""),
                    "body": body[:500],
                })

        # Build text conversation history (for context)
        text_history = []
        for msg in texts:
            text_history.append({
                "role": "lead" if msg.get("isIncoming") else "agent",
                "message": msg.get("message", ""),
                "date": msg.get("created") or msg.get("sent", ""),
                "by": msg.get("userName", ""),
                "delivered": msg.get("deliveryStatus", ""),
            })

        return {
            "person_id": person_id,
            "name": f"{profile.get('firstName', '')} {profile.get('lastName', '')}".strip(),
            "first_name": profile.get("firstName", ""),
            "source": profile.get("source", ""),
            "stage": profile.get("stage", ""),
            "ai_summary": ai_summary,
            "tags": tags,
            "street": profile.get("streetAddress", "") or "",
            "city": profile.get("city", "") or "",
            "price": profile.get("price"),
            "timeframe": profile.get("timeframe", ""),
            "deals": deals,
            "text_history": text_history,
            "call_summaries": call_summaries,
            "notes_count": len(notes),
            "colleague_interactions": sorted(colleague_names),
            "assigned_to": profile.get("assignedTo", ""),
            "last_activity": profile.get("lastActivity", ""),
            "created": profile.get("created", ""),
        }

    def get_recent_incoming(self, person_id: int) -> Optional[dict]:
        """
        Check if this contact has a new incoming text. Returns the
        latest incoming message dict, or None.
        """
        texts = self.get_text_messages(person_id, limit=5)
        for msg in texts:
            if msg.get("isIncoming"):
                return msg
        return None

    # ── Bulk Operations ──────────────────────────────────

    def get_all_leads_for_prospecting(self) -> dict[str, list[Lead]]:
        """
        Pull leads from all priority lists.
        Returns a dict: { list_name: [Lead, ...] }
        """
        from config import PRIORITY_LISTS

        results = {}
        for plist in PRIORITY_LISTS:
            name = plist["name"]
            logger.info(f"Fetching: {name}")

            if "smart_list_id" in plist:
                leads = self.get_all_from_smart_list(plist["smart_list_id"])
            elif "filter" in plist:
                leads = self.get_people(limit=200, **plist["filter"])
            else:
                leads = []

            results[name] = leads
            logger.info(f"  → {len(leads)} leads")
            time.sleep(1)

        return results
