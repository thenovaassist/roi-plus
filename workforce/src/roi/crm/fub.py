"""Follow Up Boss adapter: maps FUB's API onto the CRM contract."""
from __future__ import annotations

from ..fub import FUB, FUBError
from .base import CRM, CRMError, Person

DEFAULT_APP = "https://app.followupboss.com"


def _s(v):
    return None if v is None or v == "" else str(v)


def _person(p: dict, app: str) -> Person:
    phones = [{"number": x.get("value"), "type": (x.get("type") or "").lower(), "bad": bool(x.get("isBad")),
               "dnc": bool(x.get("isDnc") or x.get("isDNC"))} for x in (p.get("phones") or []) if isinstance(x, dict)]
    emails = [x.get("value") for x in (p.get("emails") or []) if isinstance(x, dict) and x.get("value")]
    tags = [t if isinstance(t, str) else (t.get("name") or "") for t in (p.get("tags") or [])]
    pid = _s(p.get("id"))
    return {"crm_id": pid, "first_name": p.get("firstName") or "", "last_name": p.get("lastName") or "",
            "phone": phones[0]["number"] if phones else None, "phones": phones,
            "email": emails[0] if emails else None, "emails": emails, "tags": [t for t in tags if t],
            "source": p.get("source"), "stage": p.get("stage"), "assigned_user_id": _s(p.get("assignedUserId")),
            "created": p.get("created"), "last_activity": p.get("lastActivity"),
            "link": f"{app}/2/people/view/{pid}" if pid else None}


class FUBAdapter(CRM):
    provider = "fub"

    def __init__(self, client: FUB, base_url: str | None = None):
        self.c = client
        self.app = (base_url or DEFAULT_APP).rstrip("/")

    @classmethod
    def from_key(cls, api_key, system=None, system_key=None, base_url=None):
        return cls(FUB(api_key, system, system_key), base_url)

    def _call(self, fn, *a, **kw):
        try:
            return fn(*a, **kw)
        except FUBError as e:
            raise CRMError(str(e)) from e

    # ---- reads ----
    def whoami(self):
        me = self._call(self.c.me)
        return {"id": _s(me.get("id")), "name": me.get("name"), "email": me.get("email"), "role": me.get("role")}

    def users(self):
        return [{"id": _s(u.get("id")), "name": u.get("name"), "email": u.get("email"), "role": u.get("role")}
                for u in self._call(self.c.users)]

    def people(self, limit=25, offset=0):
        return [_person(p, self.app) for p in self._call(self.c.people, limit=limit, offset=offset)]

    def person(self, crm_id):
        return _person(self._call(self.c.person, crm_id), self.app)

    def lists(self):
        data = self._call(self.c._req, "GET", "/smartLists", {"limit": 100})
        return [{"id": _s(x.get("id")), "name": x.get("name")} for x in data.get("smartlists", data.get("smartLists", []))]

    def list_people(self, list_id, limit=100, offset=0):
        data = self._call(self.c._req, "GET", "/people", {"smartListId": list_id, "limit": limit, "offset": offset})
        return [_person(p, self.app) for p in data.get("people", [])]

    def calls(self, crm_id, limit=10):
        return [{"id": _s(c.get("id")), "user_id": _s(c.get("userId")), "created": c.get("created"),
                 "incoming": bool(c.get("isIncoming"))} for c in self._call(self.c.calls, crm_id, limit)]

    def texts(self, crm_id, limit=25):
        return [{"id": _s(t.get("id")), "user_id": _s(t.get("userId")), "created": t.get("created"),
                 "incoming": bool(t.get("isIncoming")), "body": t.get("message") or ""}
                for t in self._call(self.c.text_messages, crm_id, limit)]

    # ---- writes ----
    def add_note(self, crm_id, subject, body):
        return _s(self._call(self.c.add_note, crm_id, subject, body).get("id"))

    def add_task(self, crm_id, name, due_iso, user_id=None):
        return _s(self._call(self.c.add_task, crm_id, name, due_iso, user_id).get("id"))

    def assign(self, crm_id, user_id):
        return _s(self._call(self.c.assign, crm_id, user_id).get("id")) or str(crm_id)

    def log_text(self, crm_id, body, to_number, from_number, incoming=False):
        return _s(self._call(self.c.log_text, crm_id, body, to_number, from_number, incoming).get("id"))

    def person_link(self, crm_id):
        return f"{self.app}/2/people/view/{crm_id}"
