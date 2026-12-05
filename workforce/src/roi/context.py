"""Runtime context shared by every agent, and the one path for outside effects:
proposal -> Guardian -> (approval) -> outbox -> Courier -> receipt -> audit."""
from __future__ import annotations

from dataclasses import dataclass, field

from .config import Policy
from .db import DB
from .llm import LLM
from .util import Clock, dumps, iso, new_id, payload_hash
from .vault import Vault


@dataclass
class Ctx:
    db: DB
    policy: Policy
    clock: Clock
    llm: LLM
    vault: Vault | None = None
    log: list = field(default_factory=list)  # human-readable timeline (simulator and CLI)
    crm: object = None     # the team's CRM adapter (roi.crm); Atlas reads, Courier writes
    sender: object = None  # FUB screen-sender (Courier's texting tool), only when enabled
    twilio: object = None  # Twilio client; Courier builds it from the Vault on first live send
    mls: object = None     # licensed MLS feed client (roi.mls); built from policy + Vault when unset
    provider_transports: object = None  # tests: {provider: callable(body)} for non-default AI providers
    email: object = None   # email sender (roi.providers.email); Courier builds it from the Vault when unset

    def __post_init__(self):
        # Every model call for this team is priced and checked against its daily budget.
        if self.llm is not None and getattr(self.llm, "meter", None) is None:
            from .llm import Meter
            self.llm.meter = Meter(self)

    @property
    def now(self):
        return self.clock.now()

    def say(self, agent: str, msg: str, contact_id: str | None = None):
        line = {"at": self.now, "agent": agent, "msg": msg, "contact": contact_id}
        self.log.append(line)
        self.db.audit(self.now, agent, "log", contact_id, None, msg=msg)

    def propose(self, agent: str, capability: str, contact_id: str | None, payload: dict, trace_id: str | None = None):
        from .agents import guardian, courier
        pid = new_id("prop")
        h = payload_hash({"capability": capability, "payload": payload})
        self.db.x("INSERT INTO proposals(id,organization_id,trace_id,contact_id,agent,capability,payload,payload_hash,status,created_at)"
                  " VALUES(?,?,?,?,?,?,?,?,?,?)",
                  (pid, self.db.tenant, trace_id, contact_id, agent, capability, dumps(payload), h, "pending", iso(self.now)))
        decision, reasons = guardian.decide(self, agent, capability, contact_id, payload, proposal_id=pid)
        status = {"ALLOW": "allowed", "DENY": "denied", "REVIEW": "review"}[decision]
        self.db.x("UPDATE proposals SET status=?, decision=?, reason_codes=?, decided_at=? WHERE id=?",
                  (status, decision, dumps(reasons), iso(self.now), pid))
        self.db.audit(self.now, "guardian", decision, contact_id, trace_id, proposal=pid, capability=capability, reasons=reasons)
        result = None
        if decision == "ALLOW":
            result = courier.execute(self, pid, agent, capability, contact_id, payload)
        return {"proposal_id": pid, "decision": decision, "reasons": reasons, "result": result}
