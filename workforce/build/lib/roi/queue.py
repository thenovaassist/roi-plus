"""The always-on worker loop. Run N copies (threads, processes or containers) against one Postgres.

Each worker repeats:
  1. claim the next due event for ANY team   (UPDATE ... FOR UPDATE SKIP LOCKED: two workers never get the same event)
  2. take that contact's advisory lock        (one contact is never worked on by two workers at once)
     - lock busy -> hand the event back with a short delay and take another one
  3. run Maestro for that team                (agents -> proposals -> Guardian -> Courier)
  4. mark it done or dead_letter

Exactly one worker at a time is the scheduler leader. Every `tick_seconds` it runs each team's
timers (Baton rotation, Sofia cadence, Pulse) and puts events from crashed workers back in the queue.

    roi work --workers 4                       # one process, 4 threads
    docker compose up --scale workforce=3      # 3 containers x 4 threads = 12 workers
"""
from __future__ import annotations

import os
import socket
import threading
import time
from datetime import timedelta
from typing import Callable

from .agents import maestro
from .config import Policy
from .context import Ctx
from .db import DB
from .llm import LLM
from .util import Clock
from .vault import Vault, VaultError

BUSY_RETRY_SECONDS = 2
STALE_AFTER_MINUTES = 10


def lock_subject(ev: dict) -> str | None:
    """What to lock for this event: the contact, or for a brand-new lead its FUB id / phone,
    so two webhooks for the same new person can't create two contacts in parallel."""
    if ev.get("contact_id"):
        return ev["contact_id"]
    from .util import loads
    c = (loads(ev.get("payload")) or {}).get("contact") or {}
    if c.get("crm_id"):
        return f"fub:{c['crm_id']}"
    digits = "".join(ch for ch in str(c.get("phone") or "") if ch.isdigit())[-10:]
    return f"phone:{digits}" if digits else None


def default_ctx_factory(db: DB, clock: Clock) -> Callable[[str], Ctx]:
    """Build one Ctx per team on first use: its policy, its vault, its model key."""
    def make(org: str) -> Ctx:
        policy = Policy.load(org)
        vault = Vault(org)
        try:
            key = vault.get("ANTHROPIC_API_KEY", "nova")
        except VaultError:
            key = None
        llm = LLM(key, policy.get("model_routing.models", {}))
        ctx = Ctx(db=db.for_org(org), policy=policy, clock=clock, llm=llm, vault=vault)
        try:  # the team's CRM (FUB, BoldTrail, Lofty); without a key the team runs on webhooks/manual events only
            from .crm import connect
            ctx.crm = connect(policy, vault)
        except Exception as e:
            ctx.crm = None
            ctx.say("atlas", f"CRM not connected: {e}")
        return ctx
    return make


class Worker:
    def __init__(self, dsn: str, name: str | None = None, clock: Clock | None = None,
                 ctx_factory: Callable[[DB, Clock], Callable[[str], Ctx]] | None = None,
                 handler: Callable[[Ctx, dict], None] | None = None,
                 tick_seconds: float = 30, idle_sleep: float = 1.0, run_timers: bool = True):
        self.name = name or f"{socket.gethostname()}:{os.getpid()}:{threading.get_ident() % 10000}"
        self.clock = clock or Clock()
        self.db = DB(dsn, "*")
        self._make = (ctx_factory or default_ctx_factory)(self.db, self.clock)
        self._ctx: dict[str, Ctx] = {}
        self.handler = handler or maestro.run_event
        self.tick_seconds = tick_seconds
        self.idle_sleep = idle_sleep
        self.run_timers = run_timers
        self._last_tick = 0.0
        self.processed = 0
        self.released = 0

    def ctx_for(self, org: str) -> Ctx:
        if org not in self._ctx:
            self._ctx[org] = self._make(org)
        return self._ctx[org]

    def step(self) -> bool:
        """Do one unit of work. Returns False when the queue had nothing due."""
        ev = self.db.claim_event(self.clock.now(), self.name)
        if not ev:
            return False
        ctx = self.ctx_for(ev["organization_id"])
        with ctx.db.contact_lock(lock_subject(ev)) as ok:
            if not ok:
                ctx.db.release_event(self.clock.now() + timedelta(seconds=BUSY_RETRY_SECONDS), ev["id"])
                self.released += 1
                return True
            self.handler(ctx, ev)
            self.processed += 1
        return True

    def maybe_tick(self, force: bool = False) -> bool:
        if not self.run_timers:
            return False
        if not force and time.monotonic() - self._last_tick < self.tick_seconds:
            return False
        self._last_tick = time.monotonic()
        with self.db.leader("maestro-timers") as lead:
            if not lead:
                return False
            now = self.clock.now()
            back = self.db.reclaim_stale(now, now - timedelta(minutes=STALE_AFTER_MINUTES))
            for org in self.organizations():
                ctx = self.ctx_for(org)
                try:
                    if ctx.crm:
                        from .agents import atlas, census
                        census.tick(ctx)            # map the CRM first (new team), then weekly
                        atlas.watch_handoffs(ctx)   # claims and calls in the CRM stop Baton's rotation
                        atlas.poll_replies(ctx)
                        from . import send_router
                        send_router.confirm_triggered(ctx)  # FUB automation sends: confirm on the timeline
                    from .agents import orchestrator
                    orchestrator.tick(ctx)          # the day plan at ~7 AM, from Census's Outreach List
                    maestro.tick(ctx)
                    from . import outreach
                    from .agents import insight
                    from .mls import sync as mls_sync
                    mls_sync.tick(ctx)          # Scout's copy of the licensed MLS feed (only when approved + allowed)
                    outreach.tick(ctx)          # Sofia's outreach campaigns, inside their windows
                    insight.tick(ctx)           # the morning report, once a day
                    from .agents import oversight
                    oversight.tick(ctx)         # Coach 5:00, Monitor 5:15, Ledger 21:00 + weekly (internal, to Chato)
                except Exception as e:  # one team's bad data never stops the others
                    ctx.say("maestro", f"Timer run failed for {org}: {e}")
            if back:
                print(f"[{self.name}] returned {back} stale event(s) to the queue")
        return True

    def organizations(self) -> list[str]:
        rows = self.db.q("SELECT slug FROM public.organizations WHERE slug IS NOT NULL ORDER BY slug")
        return [r["slug"] for r in rows]

    def run(self, stop: threading.Event):
        while not stop.is_set():
            self.maybe_tick()
            if not self.step():
                stop.wait(self.idle_sleep)

    def close(self):
        self.db.close()


def run_pool(dsn: str, workers: int = 4, stop: threading.Event | None = None, **kw) -> list[Worker]:
    """Start `workers` threads, each with its own database connection. Blocks until `stop` is set."""
    stop = stop or threading.Event()
    pool = [Worker(dsn, name=f"{socket.gethostname()}:{os.getpid()}:w{i}", **kw) for i in range(workers)]
    threads = [threading.Thread(target=w.run, args=(stop,), name=w.name, daemon=True) for w in pool]
    for t in threads:
        t.start()
    try:
        while not stop.is_set():
            stop.wait(1)
    except KeyboardInterrupt:
        stop.set()
    for t in threads:
        t.join(timeout=30)
    for w in pool:
        w.close()
    return pool
