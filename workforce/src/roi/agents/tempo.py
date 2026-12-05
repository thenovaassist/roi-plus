"""Tempo: the tiktok ads desk. Shared rules live in ad_desks.py so every channel is checked the same way."""
from . import ad_desks

CHANNEL = "tiktok"


def draft(ctx, brief_id: str, **kw) -> dict:
    return ad_desks.draft(ctx, CHANNEL, brief_id, **kw)
