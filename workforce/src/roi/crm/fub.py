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
        return self.segment_people("list", list_id, limit, offset)

    def calls(self, crm_id, limit=10):
        return [{"id": _s(c.get("id")), "user_id": _s(c.get("userId")), "created": c.get("created"),
                 "incoming": bool(c.get("isIncoming"))} for c in self._call(self.c.calls, crm_id, limit)]

    def texts(self, crm_id, limit=25):
        return [{"id": _s(t.get("id")), "user_id": _s(t.get("userId")), "created": t.get("created"),
                 "incoming": bool(t.get("isIncoming")), "body": t.get("message") or ""}
                for t in self._call(self.c.text_messages, crm_id, limit)]

    # ---- structure ----
    SEGMENT_PARAM = {"list": "smartListId", "pond": "assignedPondId", "stage": "stage"}

    def ponds(self):
        data = self._call(self.c._req, "GET", "/ponds", {"limit": 100})
        return [{"id": _s(x.get("id")), "name": x.get("name")} for x in data.get("ponds", [])]

    def stages(self):
        data = self._call(self.c._req, "GET", "/stages", {"limit": 100})
        return [{"id": _s(x.get("id")), "name": x.get("name")} for x in data.get("stages", [])]

    def pipelines(self):
        data = self._call(self.c._req, "GET", "/pipelines", {"limit": 100})
        return [{"id": _s(x.get("id")), "name": x.get("name"),
                 "stages": [{"id": _s(st.get("id")), "name": st.get("name")} for st in (x.get("stages") or [])]}
                for x in data.get("pipelines", [])]

    def segment_people(self, kind, key, limit=100, offset=0):
        params = {self.SEGMENT_PARAM[kind]: key, "limit": min(limit, 100), "offset": offset,
                  "fields": "allFields"}
        data = self._call(self.c._req, "GET", "/people", params)
        return [_person(p, self.app) for p in data.get("people", [])]

    def segment_count(self, kind, key):
        data = self._call(self.c._req, "GET", "/people", {self.SEGMENT_PARAM[kind]: key, "limit": 1})
        total = (data.get("_metadata") or {}).get("total")
        return int(total) if total is not None else None

    def deal_count(self, pipeline_id, stage_id=None):
        params = {"pipelineId": pipeline_id, "limit": 1}
        if stage_id:
            params["stageId"] = stage_id
        data = self._call(self.c._req, "GET", "/deals", params)
        total = (data.get("_metadata") or {}).get("total")
        return int(total) if total is not None else None

    # ---- calendar and discovery ----
    def appointments(self, user_id=None, start=None, end=None):
        out = []
        for a in self._call(self.c.appointments, user_id, start, end):
            inv = a.get("invitees") or []
            out.append({"id": _s(a.get("id")), "title": a.get("title"), "start": a.get("start"), "end": a.get("end"),
                        "user_ids": [_s(i.get("userId")) for i in inv if isinstance(i, dict) and i.get("userId")],
                        "person_ids": [_s(i.get("personId")) for i in inv if isinstance(i, dict) and i.get("personId")]})
        return out

    def appointment_types(self):
        return [{"id": _s(t.get("id")), "name": t.get("name")} for t in self._call(self.c.appointment_types)]

    def custom_fields(self):
        return [{"id": _s(f.get("id")), "name": f.get("name"), "label": f.get("label"), "type": f.get("type")}
                for f in self._call(self.c.custom_fields)]

    def webhooks(self):
        return [{"id": _s(w.get("id")), "event": w.get("event"), "url": w.get("url")} for w in self._call(self.c.webhooks)]

    PROBES = {
        "people": lambda s: s.people(limit=1),
        "smart_lists": lambda s: s.lists(),
        "ponds": lambda s: s.ponds(),
        "pipelines": lambda s: s.pipelines(),
        "users": lambda s: s.users(),
        "text_messages": lambda s: s._call(s.c._req, "GET", "/textMessages", {"limit": 1}),
        "custom_fields": lambda s: s.custom_fields(),
        "appointment_types": lambda s: s.appointment_types(),
        "appointments": lambda s: s._call(s.c.appointments, None, None, None, 1),
        "webhooks": lambda s: s.webhooks(),
    }

    # ---- writes ----
    def add_note(self, crm_id, subject, body):
        return _s(self._call(self.c.add_note, crm_id, subject, body).get("id"))

    def add_task(self, crm_id, name, due_iso, user_id=None):
        return _s(self._call(self.c.add_task, crm_id, name, due_iso, user_id).get("id"))

    def assign(self, crm_id, user_id):
        return _s(self._call(self.c.assign, crm_id, user_id).get("id")) or str(crm_id)

    def log_text(self, crm_id, body, to_number, from_number, incoming=False):
        return _s(self._call(self.c.log_text, crm_id, body, to_number, from_number, incoming).get("id"))

    def create_appointment(self, crm_id, title, start, end, user_ids, invite_client=False, send_invitation=False,
                           type_id=None, description="", location=""):
        # The agent must be an invitee: that is what puts it on their synced Google or Outlook calendar.
        invitees = [{"userId": int(u) if str(u).isdigit() else u} for u in user_ids]
        if invite_client:  # off by default: FUB reminders could text the client
            invitees.append({"personId": int(crm_id) if str(crm_id).isdigit() else crm_id})
        r = self._call(self.c.create_appointment, title, start, end, invitees, description, location, type_id,
                       send_invitation)
        return _s(r.get("id"))

    def set_custom_field(self, crm_id, field, value):
        # FUB custom fields are set on the person, named with the "custom" prefix (e.g. customRoiNextText)
        name = field if field.startswith("custom") else "custom" + field[:1].upper() + field[1:]
        return _s(self._call(self.c._req, "PUT", f"/people/{crm_id}", None, {name: value}).get("id")) or str(crm_id)

    def add_tag(self, crm_id, tag):
        return _s(self._call(self.c._req, "PUT", f"/people/{crm_id}?mergeTags=true", None, {"tags": [tag]}).get("id")) or str(crm_id)

    def remove_tag(self, crm_id, tag):
        # FUB replaces the whole tag list on PUT without mergeTags, so send the list minus this tag
        cur = self.person(crm_id).get("tags") or []
        keep = [t for t in cur if t.lower() != tag.lower()]
        return _s(self._call(self.c._req, "PUT", f"/people/{crm_id}", None, {"tags": keep}).get("id")) or str(crm_id)

    def person_link(self, crm_id):
        return f"{self.app}/2/people/view/{crm_id}"
