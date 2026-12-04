"""Shared test doubles: a CRM that speaks the adapter contract (roi/crm/base.py) and a Twilio sender."""
from roi.crm.base import CRM
from roi.providers.twilio import segments


class FakeTwilio:
    def __init__(self):
        self.sent = []

    def send_sms(self, from_, to, body, status_callback=None):
        self.sent.append({"from": from_, "to": to, "body": body})
        return {"sid": f"SM{len(self.sent):04d}", "status": "queued", "segments": segments(body)}


def person(pid, first, phone, *, last="", tags=(), email=None, source="Website", assigned=None, bad=False, dnc=False):
    return {"crm_id": str(pid), "first_name": first, "last_name": last, "phone": phone,
            "phones": [{"number": phone, "type": "mobile", "bad": bad, "dnc": dnc}] if phone else [],
            "email": email, "emails": [email] if email else [], "tags": list(tags), "source": source, "stage": "Lead",
            "assigned_user_id": assigned, "created": None, "last_activity": None,
            "link": f"https://app.followupboss.com/2/people/view/{pid}"}


class FakeCRM(CRM):
    provider = "fub"

    def __init__(self):
        self.people_by, self.lists_by, self.calls_by, self.texts_by = {}, {}, {}, {}
        self.logged, self.notes, self.tasks, self.assigned = [], [], [], []

    def add_person(self, p, list_id=None):
        self.people_by[p["crm_id"]] = p
        if list_id:
            self.lists_by.setdefault(str(list_id), []).append(p["crm_id"])
        return p

    def person(self, crm_id):
        return self.people_by.get(str(crm_id), {"crm_id": str(crm_id), "assigned_user_id": None})

    def lists(self):
        names = getattr(self, "list_names", {})
        return [{"id": k, "name": names.get(k, f"List {k}")} for k in self.lists_by]

    def list_people(self, list_id, limit=100, offset=0):
        ids = self.lists_by.get(str(list_id), [])[offset:offset + limit]
        return [self.people_by[i] for i in ids]

    # ---- structure ----
    def ponds(self):
        return [{"id": k, "name": v} for k, v in getattr(self, "pond_names", {}).items()]

    def stages(self):
        return [{"id": str(i), "name": n} for i, n in enumerate(getattr(self, "stage_names", []), 1)]

    def pipelines(self):
        return getattr(self, "pipeline_defs", [])

    def _segment_ids(self, kind, key):
        if kind == "list":
            return self.lists_by.get(str(key), [])
        if kind == "pond":
            return getattr(self, "ponds_by", {}).get(str(key), [])
        return [pid for pid, p in self.people_by.items() if (p.get("stage") or "") == key]

    def segment_people(self, kind, key, limit=100, offset=0):
        return [self.people_by[i] for i in self._segment_ids(kind, key)[offset:offset + limit]]

    def segment_count(self, kind, key):
        return len(self._segment_ids(kind, key))

    def deal_count(self, pipeline_id, stage_id=None):
        return getattr(self, "deals", {}).get((pipeline_id, stage_id), 0)

    def calls(self, crm_id, limit=10):
        return self.calls_by.get(str(crm_id), [])

    def texts(self, crm_id, limit=25):
        return self.texts_by.get(str(crm_id), [])

    def add_note(self, crm_id, subject, body):
        self.notes.append((crm_id, subject)); return str(len(self.notes))

    def add_task(self, crm_id, name, due_iso, user_id=None):
        self.tasks.append((crm_id, name)); return str(len(self.tasks))

    def assign(self, crm_id, user_id):
        self.assigned.append((crm_id, user_id)); return str(crm_id)

    def log_text(self, crm_id, body, to_number, from_number, incoming=False):
        self.logged.append((crm_id, body, to_number)); return str(len(self.logged))

    def person_link(self, crm_id):
        return f"https://app.followupboss.com/2/people/view/{crm_id}"
