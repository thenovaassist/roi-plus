"""The brokerage's licensed MLS feed (RESO Web API). Read-only. Scout syncs it; Jarvis and Scout read the copy.

Configured at onboarding (roi roy mls): integrations.mls in the team's policy, token in the Vault.
Never an agent's personal MLS login.
"""
from __future__ import annotations

from .reso import RESO, MLSError, build_filter, normalize


def connect(policy, vault, requester: str = "scout") -> RESO | None:
    m = policy.get("integrations.mls") or {}
    if m.get("status") != "approved" or not m.get("base_url") or not vault:
        return None
    token = vault.get(m.get("vault_key") or "MLS_FEED_TOKEN", requester)
    if not token:
        return None
    return RESO(m["base_url"], token, m.get("resource") or "Property")


__all__ = ["RESO", "MLSError", "build_filter", "normalize", "connect"]
