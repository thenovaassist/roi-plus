"""Twilio SMS (stdlib only). Used by Courier for Baton's agent alerts and, once approved, Sofia's client texts.

Credentials come from the team's Vault (TWILIO_SID, TWILIO_TOKEN; only Courier may read them).
Sender numbers are not secrets and live in the policy: courier.twilio.alerts_from and
courier.twilio.clients_from, both E.164 numbers on the team's registered A2P 10DLC campaign.
"""
from __future__ import annotations

import base64
import json
import re
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
E164 = re.compile(r"^\+[1-9]\d{7,14}$")

# GSM-7 basic set: texts using only these characters fit 160 per segment; anything else drops to 70.
_GSM7 = set("@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§"
            "¿abcdefghijklmnopqrstuvwxyzäöñüà")
_GSM7_EXT = set("^{}\\[~]|€")


class TwilioError(Exception):
    pass


def e164(phone: str | None) -> str | None:
    """US-first normalization: 10 digits -> +1XXXXXXXXXX. Returns None when it can't be made valid."""
    if not phone:
        return None
    p = phone.strip()
    if p.startswith("+"):
        p = "+" + re.sub(r"\D", "", p)
    else:
        d = re.sub(r"\D", "", p)
        p = "+1" + d if len(d) == 10 else ("+" + d if len(d) == 11 and d.startswith("1") else "")
    return p if E164.match(p) else None


def segments(text: str) -> int:
    """How many SMS segments Twilio will bill for this text."""
    if all(ch in _GSM7 or ch in _GSM7_EXT for ch in text):
        units = sum(2 if ch in _GSM7_EXT else 1 for ch in text)
        return 1 if units <= 160 else -(-units // 153)
    n = len(text.encode("utf-16-le")) // 2
    return 1 if n <= 70 else -(-n // 67)


def _http_post(url: str, auth: str, form: dict) -> dict:
    req = urllib.request.Request(url, data=urllib.parse.urlencode(form).encode(), method="POST",
                                 headers={"Authorization": f"Basic {auth}",
                                          "Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise TwilioError(f"Twilio {e.code}: {e.read()[:300]!r}")


class Twilio:
    def __init__(self, account_sid: str, auth_token: str, transport=None):
        if not account_sid or not auth_token:
            raise TwilioError("Twilio credentials missing. Run: roi vault set TWILIO_SID / TWILIO_TOKEN")
        self.sid = account_sid
        self._auth = base64.b64encode(f"{account_sid}:{auth_token}".encode()).decode()
        self._post = transport or _http_post

    def send_sms(self, from_: str, to: str, body: str, status_callback: str | None = None) -> dict:
        to_n, from_n = e164(to), e164(from_)
        if not to_n:
            raise TwilioError(f"Not a valid phone number: {to!r}")
        if not from_n:
            raise TwilioError("Sender number is missing or not E.164")
        form = {"From": from_n, "To": to_n, "Body": body}
        if status_callback:
            form["StatusCallback"] = status_callback
        r = self._post(API.format(sid=self.sid), self._auth, form)
        return {"sid": r.get("sid"), "status": r.get("status"), "segments": int(r.get("num_segments") or segments(body))}
