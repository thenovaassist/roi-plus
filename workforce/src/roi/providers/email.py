"""Email for Courier (SendGrid v3). Only Courier calls this, and only for what Guardian allowed.
The key comes from the Vault (SENDGRID_API_KEY) and never appears in an error or a log line."""
from __future__ import annotations

import base64
import json
import urllib.error
import urllib.request

URL = "https://api.sendgrid.com/v3/mail/send"


class EmailError(Exception):
    pass


class SendGrid:
    def __init__(self, api_key: str, opener=None):
        if not api_key:
            raise EmailError("No SENDGRID_API_KEY in the Vault")
        self._key = api_key
        self.open = opener or urllib.request.urlopen

    def send(self, from_: str, to: str, subject: str, text: str, reply_to: str | None = None,
             attachment: tuple[str, bytes] | None = None) -> dict:
        body = {"personalizations": [{"to": [{"email": to}]}], "from": {"email": from_}, "subject": subject,
                "content": [{"type": "text/plain", "value": text}]}
        if reply_to:
            body["reply_to"] = {"email": reply_to}
        if attachment:
            name, data = attachment
            body["attachments"] = [{"content": base64.b64encode(data).decode(), "filename": name,
                                    "type": "application/pdf", "disposition": "attachment"}]
        req = urllib.request.Request(URL, data=json.dumps(body).encode(), method="POST",
                                     headers={"Authorization": f"Bearer {self._key}", "Content-Type": "application/json"})
        try:
            with self.open(req, timeout=30) as r:
                return {"id": r.headers.get("X-Message-Id") if hasattr(r, "headers") else None, "status": getattr(r, "status", 202)}
        except urllib.error.HTTPError as e:
            raise EmailError(f"email provider -> {e.code}")
