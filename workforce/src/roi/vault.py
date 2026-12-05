"""Vault: credential custodian.

Holds each tenant's logins and API keys encrypted. Agents ask Vault for a secret by name;
Vault checks that the agent is allowed to use it, logs the access (never the value), and
hands it back. The team always owns its data; Vault guards credentials, it doesn't hold data hostage.

Master key lookup order: ROI_VAULT_KEY env var -> macOS Keychain (if `keyring` installed)
-> ~/.roi/keys/<tenant>.key (created with 0600 permissions).
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from cryptography.fernet import Fernet

from .config import tenant_dir

# Which agent may read which secret (least access).
ACCESS = {
    "atlas": {"FUB_API_KEY", "FUB_SYSTEM", "FUB_SYSTEM_KEY", "LOFTY_ACCESS_TOKEN"},
    "courier": {"FUB_API_KEY", "FUB_SYSTEM", "FUB_SYSTEM_KEY", "TWILIO_SID", "TWILIO_TOKEN", "SENDGRID_API_KEY",
                "LOFTY_ACCESS_TOKEN"},
    "nova": {"ANTHROPIC_API_KEY"},
    "sofia": {"ANTHROPIC_API_KEY"},
    "baton": {"ANTHROPIC_API_KEY"},
    "booker": {"GOOGLE_CALENDAR_TOKEN"},
    "router": {"XAI_API_KEY", "META_MODEL_API_KEY"},   # other AI providers, per config/routing.yaml
    "scout": {"MLS_FEED_TOKEN"},      # the brokerage's licensed MLS feed (read-only)
    "census": {"MLS_FEED_TOKEN"},     # one test read when researching the team's setup
    "cli": {"FUB_API_KEY", "FUB_SYSTEM", "FUB_SYSTEM_KEY", "ANTHROPIC_API_KEY"},  # for `roi fub whoami` etc.
}


class VaultError(Exception):
    pass


class Vault:
    def __init__(self, tenant: str):
        self.tenant = tenant
        self.dir = tenant_dir(tenant)
        self.file = self.dir / "vault.json"
        self.log = self.dir / "vault_access.log"

    # ---- master key ----
    def _key(self, create: bool = False) -> bytes | None:
        env = os.environ.get("ROI_VAULT_KEY")
        if env:
            return env.encode()
        try:
            import keyring  # optional
            k = keyring.get_password("roi-vault", self.tenant)
            if k:
                return k.encode()
            if create:
                k = Fernet.generate_key().decode()
                keyring.set_password("roi-vault", self.tenant, k)
                return k.encode()
        except Exception:
            pass
        kf = Path.home() / ".roi" / "keys" / f"{self.tenant}.key"
        if kf.exists():
            return kf.read_bytes().strip()
        if create:
            kf.parent.mkdir(parents=True, exist_ok=True)
            k = Fernet.generate_key()
            kf.write_bytes(k)
            os.chmod(kf, 0o600)
            return k
        return None

    def _load(self) -> dict:
        return json.loads(self.file.read_text()) if self.file.exists() else {}

    def _save(self, data: dict):
        self.dir.mkdir(parents=True, exist_ok=True)
        self.file.write_text(json.dumps(data, indent=2))
        os.chmod(self.file, 0o600)

    def _log(self, action: str, name: str, requester: str, ok: bool):
        self.dir.mkdir(parents=True, exist_ok=True)
        with open(self.log, "a") as f:
            f.write(json.dumps({"at": datetime.now(timezone.utc).isoformat(), "action": action,
                                "name": name, "requester": requester, "ok": ok}) + "\n")

    # ---- public ----
    def set(self, name: str, value: str):
        key = self._key(create=True)
        data = self._load()
        data[name] = Fernet(key).encrypt(value.encode()).decode()
        self._save(data)
        self._log("set", name, "human", True)

    def names(self) -> list[str]:
        return sorted(self._load().keys())

    def revoke(self, name: str) -> bool:
        data = self._load()
        ok = data.pop(name, None) is not None
        self._save(data)
        self._log("revoke", name, "human", ok)
        return ok

    def get(self, name: str, requester: str) -> str | None:
        if name not in ACCESS.get(requester, set()):
            self._log("get_denied", name, requester, False)
            raise VaultError(f"{requester} is not allowed to read {name}")
        data = self._load()
        if name in data:
            key = self._key()
            if not key:
                raise VaultError("Vault master key not found (set ROI_VAULT_KEY or restore the key file)")
            self._log("get", name, requester, True)
            return Fernet(key).decrypt(data[name].encode()).decode()
        # development fallback: environment variable with the same name
        val = os.environ.get(name)
        self._log("get_env" if val else "get_missing", name, requester, bool(val))
        return val

    def access_log(self, last: int = 20) -> list[dict]:
        if not self.log.exists():
            return []
        lines = self.log.read_text().strip().splitlines()
        return [json.loads(l) for l in lines[-last:]]
