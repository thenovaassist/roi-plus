"""The CRM contract. Every adapter implements these methods and returns these shapes.

Person:  {"crm_id", "first_name", "last_name", "phone", "phones": [{"number", "type", "bad", "dnc"}],
          "email", "emails": [str], "tags": [str], "source", "stage", "assigned_user_id",
          "created", "last_activity", "link"}
Call:    {"id", "user_id", "created", "incoming"}
Text:    {"id", "user_id", "created", "incoming", "body"}
User:    {"id", "name", "email", "role"}
List:    {"id", "name"}
Pond:    {"id", "name"}
Stage:   {"id", "name"}
Pipeline:{"id", "name", "stages": [{"id", "name"}]}
Appointment: {"id", "title", "start", "end", "user_ids": [str], "person_ids": [str]}
Counts are ints, or None when the CRM can't say without paging the whole set.
Writes return the CRM's id for what was created, as a string.
"""
from __future__ import annotations

from typing import TypedDict


class CRMError(Exception):
    pass


class CRMNotSupported(CRMError):
    pass


class Person(TypedDict, total=False):
    crm_id: str
    first_name: str
    last_name: str
    phone: str | None
    phones: list
    email: str | None
    emails: list
    tags: list
    source: str | None
    stage: str | None
    assigned_user_id: str | None
    created: str | None
    last_activity: str | None
    link: str | None


class CRM:
    provider = "base"

    # ---- reads ----
    def whoami(self) -> dict: raise CRMNotSupported("whoami")
    def users(self) -> list[dict]: raise CRMNotSupported("users")
    def people(self, limit: int = 25, offset: int = 0) -> list[Person]: raise CRMNotSupported("people")
    def person(self, crm_id: str) -> Person: raise CRMNotSupported("person")
    def lists(self) -> list[dict]: raise CRMNotSupported("lists")
    def list_people(self, list_id: str, limit: int = 100, offset: int = 0) -> list[Person]: raise CRMNotSupported("list_people")
    def calls(self, crm_id: str, limit: int = 10) -> list[dict]: raise CRMNotSupported("calls")
    def texts(self, crm_id: str, limit: int = 25) -> list[dict]: raise CRMNotSupported("texts")

    # ---- structure (Census reads these to map the database) ----
    def ponds(self) -> list[dict]: raise CRMNotSupported("ponds")
    def stages(self) -> list[dict]: raise CRMNotSupported("stages")
    def pipelines(self) -> list[dict]: raise CRMNotSupported("pipelines")
    def segment_people(self, kind: str, key: str, limit: int = 100, offset: int = 0) -> list[Person]:
        """kind: list | pond | stage. People in that segment."""
        raise CRMNotSupported("segment_people")
    def segment_count(self, kind: str, key: str) -> int | None: raise CRMNotSupported("segment_count")
    def deal_count(self, pipeline_id: str, stage_id: str | None = None) -> int | None: raise CRMNotSupported("deal_count")

    # ---- calendar and discovery (Census researches these) ----
    def appointments(self, user_id: str | None = None, start: str | None = None, end: str | None = None) -> list[dict]:
        raise CRMNotSupported("appointments")
    def appointment_types(self) -> list[dict]: raise CRMNotSupported("appointment_types")
    def custom_fields(self) -> list[dict]: raise CRMNotSupported("custom_fields")
    def webhooks(self) -> list[dict]: raise CRMNotSupported("webhooks")

    def probe(self, name: str) -> dict:
        """Try one cheap READ for a capability with this team's key. Never writes.
        Returns {"ok": True|False|None, "detail": str}; None means the adapter has no probe for it."""
        fn = self.PROBES.get(name)
        if not fn:
            return {"ok": None, "detail": "no probe"}
        try:
            fn(self)
            return {"ok": True, "detail": "read ok"}
        except CRMNotSupported as e:
            return {"ok": False, "detail": f"adapter has no {e}"}
        except CRMError as e:
            return {"ok": False, "detail": str(e)[:200]}

    PROBES: dict = {}

    # ---- writes (Courier only) ----
    def add_note(self, crm_id: str, subject: str, body: str) -> str: raise CRMNotSupported("add_note")
    def add_task(self, crm_id: str, name: str, due_iso: str, user_id: str | None = None) -> str: raise CRMNotSupported("add_task")
    def assign(self, crm_id: str, user_id: str) -> str: raise CRMNotSupported("assign")
    def log_text(self, crm_id: str, body: str, to_number: str, from_number: str, incoming: bool = False) -> str:
        raise CRMNotSupported("log_text")
    def set_custom_field(self, crm_id: str, field: str, value) -> str: raise CRMNotSupported("set_custom_field")
    def add_tag(self, crm_id: str, tag: str) -> str: raise CRMNotSupported("add_tag")
    def remove_tag(self, crm_id: str, tag: str) -> str: raise CRMNotSupported("remove_tag")
    def create_appointment(self, crm_id: str, title: str, start: str, end: str, user_ids: list[str],
                           invite_client: bool = False, send_invitation: bool = False, type_id: str | None = None,
                           description: str = "", location: str = "") -> str:
        raise CRMNotSupported("create_appointment")

    def person_link(self, crm_id: str) -> str | None:
        return None


def textable_phone(person: Person) -> str | None:
    """First number that isn't marked bad or do-not-call in the CRM."""
    for p in person.get("phones") or []:
        if p.get("number") and not p.get("bad") and not p.get("dnc"):
            return p["number"]
    return None


def to_contact(person: Person, roster_by_user: dict | None = None) -> dict:
    """A CRM person as a Workforce contact row (what Atlas upserts)."""
    roster_by_user = roster_by_user or {}
    return {"crm_id": person.get("crm_id"), "first_name": person.get("first_name") or "",
            "last_name": person.get("last_name") or "", "phone": textable_phone(person) or person.get("phone"),
            "email": person.get("email"), "source": person.get("source"), "stage": person.get("stage"),
            "owner": roster_by_user.get(str(person.get("assigned_user_id") or "")),
            "created_at": person.get("created"), "last_human_activity_at": person.get("last_activity"),
            "tags": person.get("tags") or []}
