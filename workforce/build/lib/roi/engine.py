"""Demo engine: an endless stream of synthetic leads running through the real pipeline.

Used by `roi dashboard --demo` (live, forever) and by `roi dashboard --record` (a fixed day
saved for replay). Fixed clock, in-memory database, shadow mode: nothing leaves the machine.
"""
from __future__ import annotations

import heapq
import itertools
import json
import random
from datetime import timedelta
from zoneinfo import ZoneInfo

from .sim import Sim

FIRST = ["Maria", "James", "David", "Ana", "Tom", "Luis", "Priya", "Marcus", "Elena", "Jorge", "Brianna", "Kevin",
         "Alicia", "Ramon", "Tasha", "Diego", "Hannah", "Omar", "Lucia", "Chris", "Valeria", "Andre", "Nina", "Sam"]

# (weight, kind, contact fields, opening message)
LEADS = [
    (3, "hot_es", {"source": "Instagram DM (Lens)"}, "Hola, quiero ver la casa en 79928 este fin de semana. Busco 3 recámaras hasta 310k"),
    (3, "hot_call", {"source": "Instagram DM (Lens)"}, "Can you call me? I want to see the one in 79938"),
    (2, "seller", {"source": "Website seller form", "inquiry_type": "seller_form"}, "What's my home worth? Thinking about selling in 2 months"),
    (2, "finance", {"source": "Website"}, "Am I able to get pre-approved with a 640 credit score?"),
    (4, "warm", {"source": "Website", "inquiry_type": "general"}, None),
    (2, "warm_fb", {"source": "Facebook Lead Ad", "inquiry_type": "general"}, "Looking for 3 bed under 290k in 79936"),
    (2, "nurture", {"source": "Zillow"}, "Just browsing, probably next year"),
    (1, "optout", {"source": "Zillow", "inquiry_type": "general"}, None),
    (1, "quiet", {"source": "Instagram DM (Lens)"}, "Can I see it today?"),  # nobody answers fast
]


class Engine:
    def __init__(self, seed: int = 7, lead_every_minutes=(8, 25), workday=("08:00", "19:30")):
        self.rng = random.Random(seed)
        self.sim = Sim()
        self.ctx = self.sim.ctx
        self.queue = []  # (when, seq, fn)
        self.seq = itertools.count()
        self.every = lead_every_minutes
        self.day = workday
        self.tz = ZoneInfo(self.ctx.policy.tz)
        self.next_lead = self.ctx.now + timedelta(minutes=2)
        self.names = itertools.cycle(self.rng.sample(FIRST, len(FIRST)))

    def at(self, minutes: float, fn):
        heapq.heappush(self.queue, (self.ctx.now + timedelta(minutes=minutes), next(self.seq), fn))

    # ---- lead behaviors ----
    def spawn(self):
        weights = [w for w, *_ in LEADS]
        _, kind, fields, msg = self.rng.choices(LEADS, weights)[0]
        name = next(self.names)
        phone = "915555" + str(self.rng.randint(1000, 9999))
        extra = {}
        if kind == "finance":
            extra = {"owner": "carla", "last_human_activity_at": (self.ctx.now - timedelta(days=4)).isoformat()}
        cid = self.sim.lead(first_name=name, last_name=self.rng.choice("ABCDGHKLMPRST") + ".", phone=phone,
                            message=msg, **fields, **extra)
        r = self.rng
        if kind in ("hot_es", "hot_call", "seller", "finance"):
            self.at(r.uniform(1, 8), lambda: self._accept_and_call(cid))
        elif kind == "quiet":
            self.at(r.uniform(13, 20), lambda: self._accept_and_call(cid, delay=r.uniform(2, 6)))
        elif kind in ("warm", "warm_fb"):
            if r.random() < 0.6:
                self.at(r.uniform(20, 180), lambda: self.sim.reply(cid, r.choice([
                    "Probably 5 months, our lease ends in May", "We're renting right now, maybe in the spring",
                    "Around 4 months. 3 bed would be ideal"])))
                if r.random() < 0.5:
                    self.at(r.uniform(200, 400), lambda: self._yes_to_consult(cid))
        elif kind == "optout":
            self.at(r.uniform(30, 120), lambda: self.sim.reply(cid, "STOP"))

    def _accept_and_call(self, cid, delay=None):
        h = self.ctx.db.one("SELECT * FROM handoffs WHERE contact_id=? ORDER BY created_at DESC LIMIT 1", (cid,))
        if not h or h["state"] not in ("rotating", "escalated"):
            return
        offered = json.loads(h["offered"] or "[]") or self.ctx.policy.escalation_contacts()
        agent = self.rng.choice(offered)
        self.sim.accept(cid, agent)
        if self.rng.random() < 0.9:
            self.at(delay or self.rng.uniform(1, 4), lambda: self.sim.human(cid, agent, "call"))

    def _yes_to_consult(self, cid):
        outs = [m for m in self.ctx.db.messages(cid, 4) if m["direction"] == "out"]
        if outs:
            self.sim.reply(cid, "Yes, that would be helpful")

    # ---- clock ----
    def step(self, minutes: int = 1):
        """Advance the simulated clock and run everything that is due. Nights are skipped."""
        for _ in range(minutes):
            local = self.ctx.now.astimezone(self.tz)
            start_h, start_m = map(int, self.day[0].split(":"))
            end_h, end_m = map(int, self.day[1].split(":"))
            if (local.hour, local.minute) >= (end_h, end_m):
                nxt = (local + timedelta(days=1)).replace(hour=start_h, minute=start_m, second=0, microsecond=0)
                skip = (nxt - local).total_seconds() / 60
                self.ctx.say("maestro", "Night shift: contact hours closed. Rotations and messages wait for the morning.")
                self.sim.wait(minutes=skip, step_minutes=30)
                self.next_lead = self.ctx.now + timedelta(minutes=self.rng.uniform(*self.every))
            self.sim.wait(minutes=1)
            loc = self.ctx.now.astimezone(self.tz)
            if loc.minute == 0 and loc.hour in (9, 12, 15, 18):
                from .agents import insight
                r = insight.report(self.ctx)
                self.ctx.say("insight", f"Check-in: {r['handoffs']} hand-offs, {r['handoffs_accepted']} accepted, "
                             f"median {r['median_minutes_to_accept']} min to accept, {r['incidents']} incidents, "
                             f"{r['outbox'].get('shadow_sent', 0)} actions recorded in shadow")
            while self.queue and self.queue[0][0] <= self.ctx.now:
                _, _, fn = heapq.heappop(self.queue)
                fn()
            if self.ctx.now >= self.next_lead:
                self.spawn()
                self.next_lead = self.ctx.now + timedelta(minutes=self.rng.uniform(*self.every))

    def events(self, since: int = 0) -> list[dict]:
        names = {c["id"]: c["first_name"] for c in self.ctx.db.q("SELECT id, first_name FROM contacts")}
        out = []
        for i, line in enumerate(self.ctx.log[since:], start=since):
            out.append({"i": i, "t": line["at"].isoformat(), "a": line["agent"],
                        "c": names.get(line["contact"], ""), "k": line["contact"] or "", "m": line["msg"]})
        return out
