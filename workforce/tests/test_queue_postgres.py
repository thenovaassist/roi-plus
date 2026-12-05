"""Phase 1 gate: many workers, many teams, one Postgres. Run with ROI_TEST_DSN set."""
import threading
import time
from collections import Counter
from datetime import timedelta

import pytest

from roi.db import DB
from roi.queue import Worker, lock_subject, run_pool
from roi.util import Clock, iso


def _drain(dsn, workers, timeout=60):
    """Run workers until nothing is pending or running."""
    stop = threading.Event()
    threads = [threading.Thread(target=w.run, args=(stop,), daemon=True) for w in workers]
    for t in threads:
        t.start()
    probe = DB(dsn, "*")
    deadline = time.monotonic() + timeout
    try:
        while time.monotonic() < deadline:
            left = probe.one("SELECT COUNT(*) AS n FROM events WHERE status IN ('pending','running')")["n"]
            if left == 0:
                break
            time.sleep(0.05)
    finally:
        stop.set()
        for t in threads:
            t.join(timeout=10)
        probe.close()
    assert left == 0, f"{left} events still queued after {timeout}s"


def test_workers_never_double_process_or_overlap_a_contact(pg_dsn):
    teams, contacts_per_team, events_per_contact = ["team-a", "team-b"], 15, 6
    seed = DB(pg_dsn, "team-a")
    now = Clock().now()
    for org in teams:
        db = seed.for_org(org)
        for c in range(contacts_per_team):
            for e in range(events_per_contact):
                db.emit(now, "test.work", f"{org}-c{c}", {"n": e}, priority=1 + (e % 3))
    seed.close()

    guard = threading.Lock()
    active, seen, overlaps, by_worker = Counter(), Counter(), [], Counter()

    def handler(ctx, ev):
        key = (ctx.db.tenant, ev["contact_id"])
        with guard:
            active[key] += 1
            if active[key] > 1:
                overlaps.append(key)
            seen[ev["id"]] += 1
            by_worker[ev["locked_by"]] += 1
        time.sleep(0.004)
        with guard:
            active[key] -= 1
        ctx.db.finish_event(ctx.clock.now(), ev["id"], "done")

    pool = [Worker(pg_dsn, name=f"w{i}", handler=handler, run_timers=False, idle_sleep=0.02) for i in range(6)]
    try:
        _drain(pg_dsn, pool)
    finally:
        for w in pool:
            w.close()

    total = len(teams) * contacts_per_team * events_per_contact
    assert len(seen) == total, "every event processed"
    assert max(seen.values()) == 1, "no event processed twice"
    assert overlaps == [], f"same contact handled by two workers at once: {overlaps[:5]}"
    assert len(by_worker) >= 4, f"work spread across workers: {dict(by_worker)}"
    check = DB(pg_dsn, "*")
    assert check.one("SELECT COUNT(*) AS n FROM events WHERE status='done'")["n"] == total
    check.close()


def test_only_one_scheduler_leader(pg_dsn):
    a, b = DB(pg_dsn, "*"), DB(pg_dsn, "*")
    try:
        with a.leader("maestro-timers") as lead_a:
            with b.leader("maestro-timers") as lead_b:
                assert lead_a and not lead_b
        with b.leader("maestro-timers") as lead_b:
            assert lead_b, "leadership passes on when the leader lets go"
    finally:
        a.close(), b.close()


def test_busy_contact_is_handed_back_not_dropped(pg_dsn):
    db = DB(pg_dsn, "team-a")
    now = Clock().now()
    eid = db.emit(now, "test.work", "team-a-c1", {})
    other = DB(pg_dsn, "team-a")
    try:
        with other.contact_lock("team-a-c1") as held:
            assert held
            w = Worker(pg_dsn, name="w-busy", handler=lambda ctx, ev: pytest.fail("must not run"), run_timers=False)
            assert w.step() is True and w.released == 1
            w.close()
        row = db.one("SELECT status, attempts, run_after FROM events WHERE id=?", (eid,))
        assert row["status"] == "pending" and row["attempts"] == 0 and row["run_after"] > iso(now)
    finally:
        db.close(), other.close()


def test_events_from_a_crashed_worker_are_reclaimed(pg_dsn):
    db = DB(pg_dsn, "team-a")
    now = Clock().now()
    eid = db.emit(now, "test.work", "team-a-c9", {})
    assert db.claim_event(now - timedelta(minutes=30), "dead-worker")["id"] == eid
    assert db.reclaim_stale(now, now - timedelta(minutes=10)) == 1
    assert db.one("SELECT status FROM events WHERE id=?", (eid,))["status"] == "pending"
    db.close()


def test_new_lead_lock_uses_phone_when_no_contact_yet():
    ev = {"contact_id": None, "payload": '{"contact": {"phone": "(915) 555-0101"}}'}
    assert lock_subject(ev) == "phone:9155550101"
    assert lock_subject({"contact_id": "c_1", "payload": "{}"}) == "c_1"


def test_real_pipeline_two_teams_through_the_pool(pg_dsn):
    """Real Maestro, real agents, two teams, four workers: leads land in the right team and nothing dead-letters."""
    seed = DB(pg_dsn, "team-a")
    now = Clock().now()
    leads = [("team-a", "Maria", "9155550101", "Can I see the house in 79928 this weekend? 3 bed under 310k"),
             ("team-a", "Luis", "9155550102", "Looking for 3 bed under 290k in 79936, maybe in 4 months"),
             ("team-b", "Ana", "9155550201", "Hola, quiero ver la casa hoy"),
             ("team-b", "Tom", "9155550202", "STOP")]
    for org, name, phone, msg in leads:
        seed.for_org(org).emit(now, "lead.created", None,
                               {"contact": {"first_name": name, "phone": phone, "source": "Website"}, "message": msg}, 1)
    seed.close()

    stop = threading.Event()
    t = threading.Thread(target=run_pool, args=(pg_dsn,), kwargs={"workers": 4, "stop": stop, "tick_seconds": 0.2,
                                                                  "idle_sleep": 0.05}, daemon=True)
    t.start()
    probe = DB(pg_dsn, "*")
    try:
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if probe.one("SELECT COUNT(*) AS n FROM events WHERE status IN ('pending','running')")["n"] == 0:
                break
            time.sleep(0.1)
        time.sleep(0.5)  # let at least one timer run happen
    finally:
        stop.set()
        t.join(timeout=30)

    dead = probe.q("SELECT type, error FROM events WHERE status='dead_letter'")
    assert dead == [], dead
    a = {r["first_name"]: r for r in probe.q("SELECT * FROM contacts WHERE organization_id='team-a'")}
    b = {r["first_name"]: r for r in probe.q("SELECT * FROM contacts WHERE organization_id='team-b'")}
    probe.close()
    assert set(a) == {"Maria", "Luis"} and set(b) == {"Ana", "Tom"}, "each lead stays in its own team"
    assert a["Maria"]["temperature"] == "HOT"
    assert b["Tom"]["suppressed"] == 1, "opt-out honored"
