"""Lofty's native text send (developer.lofty.com: POST /v1.0/message/sms/send). Only Courier's send router calls it,
and only for what Guardian and the compliance gate passed. The text goes out from the agent's Lofty virtual number and
is recorded in the lead's Lofty communication history. The token comes from the Vault and never appears in errors."""
from __future__ import annotations

import json
import urllib.error
import urllib.request

BASE = "https://api.lofty.com"


class LoftyError(Exception):
    def __init__(self, msg, status=None):
        super().__init__(msg)
        self.status = status


class LoftySMS:
    def __init__(self, token: str, base: str = BASE, opener=None):
        if not token:
            raise LoftyError("No LOFTY_ACCESS_TOKEN in the Vault")
        self._token, self.base = token, base.rstrip("/")
        self.open = opener or urllib.request.urlopen

    def send_sms(self, lead_id, content: str, phone_number: str | None = None) -> dict:
        body = {"leadId": int(lead_id) if str(lead_id).isdigit() else lead_id, "content": content}
        if phone_number:
            body["phoneNumber"], body["phoneCode"] = phone_number.lstrip("+1")[-10:], "1"
        req = urllib.request.Request(f"{self.base}/v1.0/message/sms/send", data=json.dumps(body).encode(), method="POST",
                                     headers={"Authorization": f"Bearer {self._token}", "Content-Type": "application/json",
                                              "X-Error-Status": "true"})   # errors come back as 4xx/5xx, not 200
        try:
            with self.open(req, timeout=30) as r:
                data = json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            raise LoftyError(f"Lofty send -> {e.code}", e.code)
        if not data.get("messageId"):
            raise LoftyError("Lofty send: no messageId in the response")
        return data
