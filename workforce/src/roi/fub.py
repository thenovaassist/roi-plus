"""Follow Up Boss REST client (stdlib only).

Auth: HTTP Basic with the API key as username and a blank password.
Optional X-System / X-System-Key headers if you register ROI as a FUB system.
Read methods are used by Atlas. Write methods are only ever called by Courier,
and only when the tenant is out of shadow mode AND the capability is listed as live.
"""
from __future__ import annotations

import base64
import json
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://api.followupboss.com/v1"


class FUBError(Exception):
    def __init__(self, msg, status: int | None = None):
        super().__init__(msg)
        self.status = status


class FUB:
    def __init__(self, api_key: str, system: str | None = None, system_key: str | None = None, base: str = BASE,
                 max_wait_seconds: float = 30, retries: int = 2, sleep=time.sleep):
        self.max_wait, self.retries, self.sleep = max_wait_seconds, retries, sleep
        if not api_key:
            raise FUBError("No FUB API key. Run: roi vault set FUB_API_KEY")
        self.base = base
        token = base64.b64encode(f"{api_key}:".encode()).decode()
        self.headers = {"Authorization": f"Basic {token}", "Accept": "application/json",
                        "Content-Type": "application/json"}
        if system:
            self.headers["X-System"] = system
        if system_key:
            self.headers["X-System-Key"] = system_key

    def _req(self, method: str, path: str, params: dict | None = None, body: dict | None = None):
        url = self.base + path + ("?" + urllib.parse.urlencode(params) if params else "")
        data = json.dumps(body).encode() if body is not None else None
        for attempt in range(self.retries + 1):
            req = urllib.request.Request(url, data=data, method=method, headers=self.headers)
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    raw = r.read()
                    return json.loads(raw) if raw else {}
            except urllib.error.HTTPError as e:
                # FUB rate limits on a sliding 10 s window. A 429 means the request was NOT processed,
                # so waiting Retry-After and sending it again can't double a write.
                if e.code == 429 and attempt < self.retries:
                    try:
                        wait = float(e.headers.get("Retry-After") or 10)
                    except ValueError:
                        wait = 10.0
                    if wait <= self.max_wait:
                        self.sleep(wait)
                        continue
                raise FUBError(f"{method} {path} -> {e.code}: {e.read()[:300]!r}", e.code)

    # ---- read ----
    def me(self):
        return self._req("GET", "/me")

    def users(self):
        return self._req("GET", "/users", {"limit": 100}).get("users", [])

    def people(self, limit: int = 25, offset: int = 0, sort: str = "-created"):
        return self._req("GET", "/people", {"limit": limit, "offset": offset, "sort": sort}).get("people", [])

    def notes(self, person_id, limit: int = 25):
        return self._req("GET", "/notes", {"personId": person_id, "limit": limit}).get("notes", [])

    def person(self, person_id):
        return self._req("GET", f"/people/{person_id}")

    def text_messages(self, person_id, limit: int = 25):
        return self._req("GET", "/textMessages", {"personId": person_id, "limit": limit}).get("textmessages", [])

    def calls(self, person_id, limit: int = 25):
        return self._req("GET", "/calls", {"personId": person_id, "limit": limit}).get("calls", [])

    def appointments(self, user_id=None, start=None, end=None, limit: int = 100):
        params = {"limit": limit}
        if user_id:
            params["userId"] = user_id
        if start and end:
            params.update(start=start, end=end)
        return self._req("GET", "/appointments", params).get("appointments", [])

    def appointment_types(self):
        return self._req("GET", "/appointmentTypes", {"limit": 100}).get("appointmenttypes", [])

    def custom_fields(self):
        return self._req("GET", "/customFields", {"limit": 100}).get("customfields", [])

    def webhooks(self):
        return self._req("GET", "/webhooks", {"limit": 10}).get("webhooks", [])

    # ---- write (Courier only) ----
    def create_appointment(self, title: str, start: str, end: str, invitees: list, description: str = "",
                           location: str = "", type_id=None, send_invitation: bool = False):
        b = {"title": title, "start": start, "end": end, "description": description, "location": location,
             # FUB's spec types invitees as a JSON string; test this on the first live booking.
             "invitees": json.dumps(invitees)}
        if type_id:
            b["typeId"] = type_id
        return self._req("POST", "/appointments?sendInvitation=" + ("true" if send_invitation else "false"), body=b)

    def add_note(self, person_id, subject: str, body: str):
        return self._req("POST", "/notes", body={"personId": person_id, "subject": subject, "body": body})

    def add_task(self, person_id, name: str, due_iso: str, assigned_user_id=None):
        b = {"personId": person_id, "name": name, "dueDate": due_iso}
        if assigned_user_id:
            b["assignedUserId"] = assigned_user_id
        return self._req("POST", "/tasks", body=b)

    def log_text(self, person_id, message: str, to_number: str, from_number: str, is_incoming: bool = False):
        """Record a text that ROI sent through Twilio on the lead's FUB timeline (FUB does not send it)."""
        return self._req("POST", "/textMessages", body={"personId": person_id, "message": message, "toNumber": to_number,
                                                        "fromNumber": from_number, "isIncoming": is_incoming})

    def assign(self, person_id, user_id):
        return self._req("PUT", f"/people/{person_id}", body={"assignedUserId": user_id})


def person_to_contact(p: dict) -> dict:
    """Map a FUB person to ROI's contact fields. Tolerant of missing keys."""
    phones = p.get("phones") or []
    emails = p.get("emails") or []
    return {
        "crm_id": str(p.get("id")),
        "first_name": p.get("firstName") or "",
        "last_name": p.get("lastName") or "",
        "phone": phones[0].get("value") if phones else None,
        "email": emails[0].get("value") if emails else None,
        "owner_fub_user": p.get("assignedUserId"),
        "owner_name": p.get("assignedTo"),
        "source": p.get("source"),
        "stage": p.get("stage"),
        "created": p.get("created"),
        "last_activity": p.get("lastActivity"),
        "tags": p.get("tags") or [],
    }
