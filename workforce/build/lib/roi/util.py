"""Small shared helpers: clock, time windows, hashing, merging."""
from __future__ import annotations

import copy
import hashlib
import json
import re
import uuid
from datetime import datetime, timedelta, timezone, time
from zoneinfo import ZoneInfo

UTC = timezone.utc


class Clock:
    """Real clock by default. Tests and the simulator use a fixed clock they can advance."""

    def __init__(self, fixed: datetime | None = None):
        self._fixed = fixed

    def now(self) -> datetime:
        return self._fixed if self._fixed else datetime.now(UTC)

    def advance(self, minutes: float = 0, seconds: float = 0) -> datetime:
        if not self._fixed:
            raise RuntimeError("advance() only works on a fixed clock")
        self._fixed = self._fixed + timedelta(minutes=minutes, seconds=seconds)
        return self._fixed

    @property
    def is_fixed(self) -> bool:
        return self._fixed is not None


def iso(dt: datetime | None) -> str | None:
    return dt.astimezone(UTC).isoformat() if dt else None


def parse(ts: str | None) -> datetime | None:
    if not ts:
        return None
    dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def payload_hash(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:16]


def dumps(obj) -> str:
    return json.dumps(obj, default=str, ensure_ascii=False)


def loads(s):
    return json.loads(s) if s else None


def deep_merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _hm(s: str) -> time:
    h, m = s.split(":")
    return time(int(h), int(m))


def local(dt: datetime, tz: str) -> datetime:
    return dt.astimezone(ZoneInfo(tz))


def window_for(day_windows: dict, local_dt: datetime):
    """day_windows: {'daily': [...]} or {'mon_sat': [...], 'sun': [...]}"""
    if "daily" in day_windows:
        return day_windows["daily"]
    return day_windows["sun"] if local_dt.weekday() == 6 else day_windows["mon_sat"]


def in_window(now: datetime, tz: str, day_windows: dict) -> bool:
    ld = local(now, tz)
    start, end = window_for(day_windows, ld)
    return _hm(start) <= ld.time() < _hm(end)


def next_window_start(now: datetime, tz: str, day_windows: dict) -> datetime:
    """Next moment the window is open (now if already open)."""
    if in_window(now, tz, day_windows):
        return now
    ld = local(now, tz)
    for add in range(0, 8):
        day = (ld + timedelta(days=add)).date()
        probe = datetime.combine(day, time(12, 0), ZoneInfo(tz))
        start, _ = window_for(day_windows, probe)
        cand = datetime.combine(day, _hm(start), ZoneInfo(tz))
        if cand > ld:
            return cand.astimezone(UTC)
    return now


def minutes_between(a: datetime, b: datetime) -> float:
    return (b - a).total_seconds() / 60.0
