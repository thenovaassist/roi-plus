"""Policy loading: repo defaults + tenant overrides (written by Roy) + roster."""
from __future__ import annotations

import os
from pathlib import Path

import yaml

from .util import deep_merge

REPO = Path(__file__).resolve().parents[3]  # monorepo root when running from a checkout


def config_dir() -> Path:
    """Policy defaults and the example roster. ROI_CONFIG_DIR wins (containers, installed package)."""
    return Path(os.environ.get("ROI_CONFIG_DIR", REPO / "config"))


def roi_home() -> Path:
    return Path(os.environ.get("ROI_HOME", REPO / "tenants"))


def tenant_dir(tenant: str) -> Path:
    return roi_home() / tenant


class Policy:
    def __init__(self, data: dict, roster: dict | None = None, tenant: str = "lightbourn-group"):
        self.data = data
        self.roster = roster or {"agents": [], "team_leads": []}
        self.tenant = tenant

    @classmethod
    def load(cls, tenant: str, defaults_path: Path | None = None) -> "Policy":
        base = yaml.safe_load(open(defaults_path or config_dir() / "policy.defaults.yaml"))
        tdir = tenant_dir(tenant)
        override, roster = {}, None
        if (tdir / "policy.yaml").exists():
            override = yaml.safe_load(open(tdir / "policy.yaml")) or {}
        if (tdir / "roster.yaml").exists():
            roster = yaml.safe_load(open(tdir / "roster.yaml"))
        elif (config_dir() / "roster.example.yaml").exists():
            roster = yaml.safe_load(open(config_dir() / "roster.example.yaml"))
        # Model routing and per-agent configs live in their own files (config/routing.yaml, config/agents/*.yaml)
        # and load under policy["routing"] and policy["agents"]; a team's policy.yaml can still override them.
        rf = config_dir() / "routing.yaml"
        if rf.exists():
            base.setdefault("routing", yaml.safe_load(open(rf)) or {})
        ad = config_dir() / "agents"
        if ad.is_dir():
            agents = base.setdefault("agents", {})
            for f in sorted(ad.glob("*.yaml")):
                agents.setdefault(f.stem, yaml.safe_load(open(f)) or {})
        data = deep_merge(base, override)
        data.setdefault("tenant", {})["id"] = tenant
        return cls(data, roster, tenant)

    def get(self, dotted: str, default=None):
        cur = self.data
        for part in dotted.split("."):
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            else:
                return default
        return cur

    @property
    def tz(self) -> str:
        return self.get("tenant.timezone", "America/Denver")

    @property
    def mode(self) -> str:
        return self.get("tenant.mode", "shadow")

    # roster helpers
    def agents(self, lead_on_only: bool = False) -> list[dict]:
        out = [a for a in self.roster.get("agents", []) if not a.get("unavailable")]
        return [a for a in out if a.get("lead_on")] if lead_on_only else out

    def agent(self, agent_id: str) -> dict | None:
        for a in self.roster.get("agents", []) + self.roster.get("team_leads", []):
            if a["id"] == agent_id:
                return a
        return None

    def escalation_contacts(self) -> list[str]:
        return self.get("baton.escalation_contacts", [])
