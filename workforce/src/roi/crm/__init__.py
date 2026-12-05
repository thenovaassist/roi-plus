"""CRM adapters: the only way the Workforce reads from or writes to a team's CRM.

Agents never see a CRM's own field names. Every adapter returns the same shapes (see base.py), so the
same Workforce runs for a team on Follow Up Boss, BoldTrail or Lofty at the same time. Which CRM a team
uses is `crm.provider` in its policy; credentials come from its Vault.

Onboarding requirement for every team: add a user named "ROI Assistant" to the CRM (admin or broker
role so it can read every lead and reassign), and create the API key under that user. The team owns
the account and can revoke ROI in one click; every action shows in the CRM's history under that name.
"""
from __future__ import annotations

from .base import CRM, CRMError, CRMNotSupported, Person, to_contact  # noqa: F401

PROVIDERS = ("fub", "boldtrail", "lofty")


def connect(policy, vault, requester: str = "atlas") -> CRM | None:
    """Build the team's CRM adapter from its policy and Vault. None when no key is stored yet."""
    provider = (policy.get("crm.provider") or "fub").lower()
    if provider == "fub":
        key = vault.get("FUB_API_KEY", requester) if vault else None
        if not key:
            return None
        from .fub import FUBAdapter
        return FUBAdapter.from_key(key, vault.get("FUB_SYSTEM", requester), vault.get("FUB_SYSTEM_KEY", requester),
                                   base_url=policy.get("fub_ui.base_url"))
    if provider in ("boldtrail", "lofty"):
        raise CRMNotSupported(
            f"The {provider} adapter is not built yet. It needs: read people and lists, read calls and texts per "
            f"person, write notes and tasks, reassign, and log a text. Confirm the team's API access level first.")
    raise CRMNotSupported(f"Unknown CRM provider {provider!r}. Known: {', '.join(PROVIDERS)}")
