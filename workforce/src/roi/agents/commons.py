"""Commons: the facebook desk. Capture logic is shared in desks.py so every platform follows the same rules."""
from . import desks

PLATFORM = "facebook"


def capture(ctx, handle: str, text: str, **kw) -> dict:
    return desks.capture(ctx, PLATFORM, handle, text, **kw)
