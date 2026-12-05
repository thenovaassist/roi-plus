"""Workforce store. Two backends behind one interface:

- Postgres (production): DSN like postgresql://... Tables live in the `workforce` schema
  (supabase/migrations/00010_workforce.sql). Many workers share one database; events are
  claimed with FOR UPDATE SKIP LOCKED and one contact is never worked on by two workers.
- SQLite (tests, simulator, laptop): a file path or ":memory:". Same tables, created here.

Agent code writes plain SQL with `?` placeholders. The Postgres backend translates them.
Every row is scoped by organization_id (the team's slug); `DB.tenant` holds it.
"""
from __future__ import annotations

import json
import re
import sqlite3
import zlib
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from .util import dumps, iso, new_id

SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS contacts (
  id TEXT PRIMARY KEY, organization_id TEXT NOT NULL, crm_contact_id TEXT, crm_id TEXT, first_name TEXT, last_name TEXT,
  phone TEXT, email TEXT, owner TEXT, source TEXT, stage TEXT, inquiry_type TEXT,
  language TEXT DEFAULT 'en', temperature TEXT, temp_reasons TEXT,
  consent_sms INTEGER DEFAULT 0, suppressed INTEGER DEFAULT 0, paused_until TEXT,
  last_human_activity_at TEXT, last_inbound_at TEXT, last_touch_at TEXT,
  cadence_step INTEGER DEFAULT 0, next_cadence_at TEXT, next_check_at TEXT, unanswered INTEGER DEFAULT 0,
  created_at TEXT, updated_at TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_contacts_crm ON contacts(organization_id, crm_id);
CREATE TABLE IF NOT EXISTS messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT, organization_id TEXT, contact_id TEXT, direction TEXT,
  channel TEXT, author TEXT, body TEXT, at TEXT
);
CREATE TABLE IF NOT EXISTS facts (
  id INTEGER PRIMARY KEY AUTOINCREMENT, organization_id TEXT, contact_id TEXT, key TEXT, value TEXT,
  label TEXT, source TEXT, as_of TEXT
);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, organization_id TEXT, type TEXT, contact_id TEXT, payload TEXT,
  priority INTEGER, status TEXT DEFAULT 'pending', trace_id TEXT, run_after TEXT, locked_by TEXT, locked_at TEXT,
  attempts INTEGER DEFAULT 0, created_at TEXT, done_at TEXT, error TEXT
);
CREATE TABLE IF NOT EXISTS proposals (
  id TEXT PRIMARY KEY, organization_id TEXT, trace_id TEXT, contact_id TEXT, agent TEXT, capability TEXT,
  payload TEXT, payload_hash TEXT, status TEXT, decision TEXT, reason_codes TEXT, created_at TEXT, decided_at TEXT
);
CREATE TABLE IF NOT EXISTS outbox (
  id TEXT PRIMARY KEY, organization_id TEXT, proposal_id TEXT UNIQUE, capability TEXT, contact_id TEXT,
  status TEXT, provider_ref TEXT, attempt INTEGER DEFAULT 0, at TEXT, detail TEXT
);
CREATE TABLE IF NOT EXISTS handoffs (
  id TEXT PRIMARY KEY, organization_id TEXT, contact_id TEXT, trace_id TEXT, reason TEXT, protected_owner TEXT,
  state TEXT, owner TEXT, created_at TEXT, started_at TEXT, accepted_at TEXT, first_call_at TEXT,
  disposition TEXT, step TEXT, offered TEXT, excluded TEXT, rotation_log TEXT, plan TEXT
);
CREATE TABLE IF NOT EXISTS offers (
  id INTEGER PRIMARY KEY AUTOINCREMENT, organization_id TEXT, agent_id TEXT, handoff_id TEXT, at TEXT, kind TEXT
);
CREATE TABLE IF NOT EXISTS seen (
  organization_id TEXT NOT NULL, provider TEXT, ref TEXT, contact_id TEXT, at TEXT,
  PRIMARY KEY(organization_id, provider, ref)
);
CREATE TABLE IF NOT EXISTS switches (
  organization_id TEXT NOT NULL, level TEXT, key TEXT, active INTEGER, at TEXT,
  PRIMARY KEY(organization_id, level, key)
);
CREATE TABLE IF NOT EXISTS audit (
  id INTEGER PRIMARY KEY AUTOINCREMENT, organization_id TEXT, at TEXT, actor TEXT, action TEXT,
  contact_id TEXT, trace_id TEXT, detail TEXT
);
CREATE TABLE IF NOT EXISTS outreach_runs (
  id TEXT PRIMARY KEY, organization_id TEXT NOT NULL, campaign TEXT, started_at TEXT, finished_at TEXT,
  mode TEXT, counts TEXT, summary TEXT
);
CREATE TABLE IF NOT EXISTS crm_map (
  id TEXT PRIMARY KEY, organization_id TEXT NOT NULL, generated_at TEXT, data TEXT, summary TEXT
);
CREATE TABLE IF NOT EXISTS crm_profile (
  id TEXT PRIMARY KEY, organization_id TEXT NOT NULL, generated_at TEXT, crm TEXT, data TEXT, summary TEXT
);
CREATE TABLE IF NOT EXISTS mls_listings (
  organization_id TEXT NOT NULL, listing_key TEXT NOT NULL, listing_id TEXT, status TEXT, price REAL,
  close_price REAL, close_date TEXT, beds REAL, baths REAL, sqft REAL, year_built INTEGER, property_type TEXT,
  city TEXT, zip TEXT, address TEXT, modified_at TEXT, days_on_market INTEGER, latitude REAL, longitude REAL,
  original_price REAL, synced_at TEXT,
  PRIMARY KEY(organization_id, listing_key)
);
CREATE TABLE IF NOT EXISTS cma_reports (
  id TEXT PRIMARY KEY, organization_id TEXT NOT NULL, requested_by TEXT, requested_at TEXT, address TEXT,
  request TEXT, status TEXT, data TEXT, summary TEXT, pdf BLOB, pdf_name TEXT, ready_at TEXT
);
CREATE TABLE IF NOT EXISTS agent_calls (
  id INTEGER PRIMARY KEY AUTOINCREMENT, organization_id TEXT NOT NULL, created_at TEXT, agent TEXT, task_type TEXT,
  prompt_version TEXT, skill_versions TEXT, experiment_id TEXT, variant_id TEXT, model TEXT, tier TEXT,
  escalated INTEGER DEFAULT 0, escalation_reason TEXT, input_tokens INTEGER DEFAULT 0, cached_tokens INTEGER DEFAULT 0,
  output_tokens INTEGER DEFAULT 0, cost_usd REAL DEFAULT 0, latency_ms INTEGER, success INTEGER, status TEXT,
  qa_score REAL, lead_id TEXT, outcome TEXT, outcome_at TEXT
);
CREATE TABLE IF NOT EXISTS consent (
  id INTEGER PRIMARY KEY AUTOINCREMENT, organization_id TEXT NOT NULL, contact_id TEXT, phone_e164 TEXT,
  scope TEXT NOT NULL, source TEXT NOT NULL, captured_at TEXT NOT NULL, evidence_url TEXT
);
CREATE TABLE IF NOT EXISTS suppression (
  phone_e164 TEXT PRIMARY KEY, reason TEXT NOT NULL, created_at TEXT, source_org TEXT
);
CREATE TABLE IF NOT EXISTS compliance_decisions (
  id TEXT PRIMARY KEY, organization_id TEXT NOT NULL, created_at TEXT, contact_id TEXT, proposal_id TEXT,
  decision TEXT NOT NULL, reasons TEXT, fix_hint TEXT, draft TEXT
);
CREATE TABLE IF NOT EXISTS prompt_versions (
  id TEXT PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL, body TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'draft',
  protected INTEGER NOT NULL DEFAULT 0, created_by TEXT NOT NULL, created_at TEXT, approved_by TEXT, approved_at TEXT
);
CREATE TABLE IF NOT EXISTS experiments (
  id TEXT PRIMARY KEY, organization_id TEXT, created_at TEXT, hypothesis TEXT NOT NULL, change_target TEXT NOT NULL,
  control_version TEXT, test_version TEXT, traffic_pct INTEGER NOT NULL, min_sample INTEGER NOT NULL,
  primary_metric TEXT NOT NULL, guardrail_metrics TEXT NOT NULL, autonomy TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'proposed', result TEXT, decided_at TEXT
);
CREATE TABLE IF NOT EXISTS census_labels (
  organization_id TEXT NOT NULL, run_id TEXT NOT NULL, crm_id TEXT NOT NULL, segment TEXT, intent TEXT, timeline TEXT,
  signals TEXT, consent TEXT, contactable INTEGER, confidence REAL, owner TEXT, notes TEXT, labeled_by TEXT,
  labeled_at TEXT, PRIMARY KEY(organization_id, run_id, crm_id)
);
CREATE TABLE IF NOT EXISTS outreach_list (
  organization_id TEXT NOT NULL, run_id TEXT NOT NULL, rank INTEGER NOT NULL, crm_id TEXT NOT NULL, score REAL,
  segment TEXT, reason TEXT, suggested_agent TEXT, created_at TEXT, PRIMARY KEY(organization_id, run_id, crm_id)
);
CREATE TABLE IF NOT EXISTS day_plans (
  organization_id TEXT NOT NULL, plan_date TEXT NOT NULL, plan TEXT, summary TEXT, reduced INTEGER DEFAULT 0,
  created_at TEXT, PRIMARY KEY(organization_id, plan_date)
);
CREATE TABLE IF NOT EXISTS number_health (
  organization_id TEXT NOT NULL, number TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'ok', reason TEXT, until TEXT,
  updated_at TEXT, PRIMARY KEY(organization_id, number)
);
CREATE TABLE IF NOT EXISTS work_items (
  id TEXT PRIMARY KEY, organization_id TEXT NOT NULL, agent TEXT NOT NULL, kind TEXT NOT NULL, subject TEXT,
  contact_id TEXT, status TEXT NOT NULL, payload TEXT, reason_codes TEXT, dedupe_key TEXT, owner TEXT, due_at TEXT,
  created_at TEXT, reviewed_by TEXT, reviewed_at TEXT, review_note TEXT
);
CREATE INDEX IF NOT EXISTS ix_work_items ON work_items(organization_id, agent, kind, status);
CREATE TABLE IF NOT EXISTS usage (
  id INTEGER PRIMARY KEY AUTOINCREMENT, organization_id TEXT NOT NULL, at TEXT NOT NULL, day TEXT NOT NULL,
  agent TEXT, tier TEXT, model TEXT, input_tokens INTEGER DEFAULT 0, output_tokens INTEGER DEFAULT 0,
  cache_read_tokens INTEGER DEFAULT 0, cache_write_tokens INTEGER DEFAULT 0, cost_usd REAL DEFAULT 0,
  urgent INTEGER DEFAULT 0, status TEXT
);
"""

ALL_TEAMS = "*"  # organization_id of a platform-wide kill switch


def is_postgres(target) -> bool:
    return isinstance(target, str) and target.startswith(("postgres://", "postgresql://"))


class DB:
    """One team's view of the store. `for_org()` gives another team's view on the same connection."""

    def __new__(cls, target, tenant: str, **kw):
        if cls is DB:
            cls = PostgresDB if is_postgres(target) else SqliteDB
        return super().__new__(cls)

    tenant: str
    backend: str

    # ---- the three primitives every agent uses ----
    def q(self, sql: str, args=()) -> list[dict]:
        raise NotImplementedError

    def one(self, sql: str, args=()):
        rows = self.q(sql, args)
        return rows[0] if rows else None

    def x(self, sql: str, args=()):
        raise NotImplementedError

    # ---- convenience ----
    def contact(self, cid: str):
        return self.one("SELECT * FROM contacts WHERE id=? AND organization_id=?", (cid, self.tenant))

    def update_contact(self, cid: str, **fields):
        if not fields:
            return
        cols = ", ".join(f"{k}=?" for k in fields)
        self.x(f"UPDATE contacts SET {cols} WHERE id=? AND organization_id=?", (*fields.values(), cid, self.tenant))

    def audit(self, now, actor, action, contact_id=None, trace_id=None, **detail):
        self.x("INSERT INTO audit(organization_id,at,actor,action,contact_id,trace_id,detail) VALUES(?,?,?,?,?,?,?)",
               (self.tenant, iso(now), actor, action, contact_id, trace_id, dumps(detail)))

    def add_message(self, now, contact_id, direction, channel, author, body):
        self.x("INSERT INTO messages(organization_id,contact_id,direction,channel,author,body,at) VALUES(?,?,?,?,?,?,?)",
               (self.tenant, contact_id, direction, channel, author, body, iso(now)))

    def messages(self, contact_id, limit=10):
        rows = self.q("SELECT * FROM messages WHERE contact_id=? AND organization_id=? ORDER BY id DESC LIMIT ?",
                      (contact_id, self.tenant, limit))
        return list(reversed(rows))

    def set_fact(self, now, contact_id, key, value, label, source):
        self.x("INSERT INTO facts(organization_id,contact_id,key,value,label,source,as_of) VALUES(?,?,?,?,?,?,?)",
               (self.tenant, contact_id, key, dumps(value), label, source, iso(now)))

    def facts(self, contact_id) -> dict:
        """Latest value per key."""
        rows = self.q("SELECT * FROM facts WHERE contact_id=? AND organization_id=? ORDER BY id", (contact_id, self.tenant))
        out = {}
        for r in rows:
            out[r["key"]] = r
        return out

    def emit(self, now, type_, contact_id=None, payload=None, priority=5, trace_id=None) -> int:
        """Queue an event for the workers. Returns its id."""
        raise NotImplementedError

    def switch_active(self, level: str, key: str) -> bool:
        r = self.one("SELECT 1 AS on_ FROM switches WHERE organization_id IN (?, ?) AND level=? AND key=? AND active=1",
                     (self.tenant, ALL_TEAMS, level, key))
        return bool(r)

    def set_switch(self, now, level: str, key: str, active: bool, all_teams: bool = False):
        self.x("INSERT INTO switches(organization_id,level,key,active,at) VALUES(?,?,?,?,?) "
               "ON CONFLICT(organization_id,level,key) DO UPDATE SET active=excluded.active, at=excluded.at",
               (ALL_TEAMS if all_teams else self.tenant, level, key, 1 if active else 0, iso(now)))

    # ---- event queue (see roi/queue.py for the worker loop) ----
    def claim_event(self, now, worker: str, org: str | None = None):
        """Take the next due pending event (optionally for one team) and mark it running."""
        raise NotImplementedError

    def finish_event(self, now, event_id: int, status: str, error: str | None = None, contact_id: str | None = None):
        self.x("UPDATE events SET status=?, done_at=?, error=?, contact_id=COALESCE(contact_id, ?), locked_by=NULL "
               "WHERE id=?", (status, iso(now), error, contact_id, event_id))

    def release_event(self, run_after, event_id: int):
        """Give a claimed event back (its contact is busy on another worker). Not counted as an attempt."""
        self.x("UPDATE events SET status='pending', run_after=?, locked_by=NULL, locked_at=NULL, attempts=attempts-1 "
               "WHERE id=?", (iso(run_after), event_id))

    def reclaim_stale(self, now, older_than) -> int:
        """Events left 'running' by a worker that died go back to pending."""
        rows = self.q("SELECT id FROM events WHERE status='running' AND locked_at<?", (iso(older_than),))
        for r in rows:
            self.x("UPDATE events SET status='pending', locked_by=NULL, locked_at=NULL WHERE id=? AND status='running'",
                   (r["id"],))
        return len(rows)

    @contextmanager
    def contact_lock(self, contact_id: str | None):
        """Yields True when this worker may work on the contact now."""
        yield True

    @contextmanager
    def leader(self, name: str):
        """Yields True for exactly one process at a time (the scheduler that runs timers)."""
        yield True

    def for_org(self, org: str) -> "DB":
        raise NotImplementedError

    def close(self):
        pass


# ---------------------------------------------------------------- SQLite


class SqliteDB(DB):
    backend = "sqlite"

    def __init__(self, target, tenant: str, _conn=None):
        self.path = str(target)
        self.tenant = tenant
        if _conn is not None:
            self.conn = _conn
            return
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SQLITE_SCHEMA)

    def q(self, sql, args=()):
        return [dict(r) for r in self.conn.execute(sql, args).fetchall()]

    def x(self, sql, args=()):
        cur = self.conn.execute(sql, args)
        self.conn.commit()
        return cur

    def emit(self, now, type_, contact_id=None, payload=None, priority=5, trace_id=None) -> int:
        cur = self.x("INSERT INTO events(organization_id,type,contact_id,payload,priority,trace_id,created_at) "
                     "VALUES(?,?,?,?,?,?,?)",
                     (self.tenant, type_, contact_id, dumps(payload or {}), priority, trace_id or new_id("tr"), iso(now)))
        return cur.lastrowid

    def claim_event(self, now, worker, org=None):
        # Single process: no other worker can race us, so select-then-update is safe.
        sql = ("SELECT * FROM events WHERE status='pending' AND (run_after IS NULL OR run_after<=?)"
               + (" AND organization_id=?" if org else "") + " ORDER BY priority, id LIMIT 1")
        ev = self.one(sql, (iso(now), org) if org else (iso(now),))
        if not ev:
            return None
        self.x("UPDATE events SET status='running', locked_by=?, locked_at=?, attempts=attempts+1 WHERE id=?",
               (worker, iso(now), ev["id"]))
        ev.update(status="running", locked_by=worker)
        return ev

    def for_org(self, org):
        return SqliteDB(self.path, org, _conn=self.conn)

    def close(self):
        self.conn.close()


# ---------------------------------------------------------------- Postgres

_PLACEHOLDER = re.compile(r"\?")
_GROUP_CONCAT = re.compile(r"GROUP_CONCAT\(([^()]+)\)", re.I)
_JSON_LIKE = re.compile(r"\b((?:\w+\.)?(?:payload|detail|reason_codes|offered|excluded|rotation_log|plan))\s+LIKE\b", re.I)


def to_pg(sql: str) -> str:
    """Translate the agents' SQLite dialect to Postgres. Kept deliberately small."""
    sql = sql.replace("%", "%%")
    sql = _JSON_LIKE.sub(lambda m: f"{m.group(1)}::text LIKE", sql)  # substring search on jsonb columns
    sql = _GROUP_CONCAT.sub(lambda m: f"string_agg(({m.group(1)})::text, ',')", sql)
    return _PLACEHOLDER.sub("%s", sql)


def _out(v):
    """Make Postgres values look like what the SQLite backend returns (agents parse strings)."""
    if isinstance(v, datetime):
        return iso(v)
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False)
    return v


def _lock_key(*parts: str) -> int:
    """Stable signed 64-bit key for pg advisory locks."""
    raw = "\x1f".join(parts).encode()
    hi, lo = zlib.crc32(raw), zlib.crc32(raw[::-1])
    n = (hi << 32) | lo
    return n - (1 << 64) if n >= (1 << 63) else n


class PostgresDB(DB):
    backend = "postgres"

    def __init__(self, target, tenant: str, _conn=None):
        import psycopg
        from psycopg.rows import dict_row

        self.dsn = target
        self.tenant = tenant
        if _conn is not None:
            self.conn = _conn
            return
        self.conn = psycopg.connect(target, autocommit=True, row_factory=dict_row)
        self.conn.execute("SET search_path TO workforce, public")

    def q(self, sql, args=()):
        cur = self.conn.execute(to_pg(sql), tuple(args))
        if cur.description is None:
            return []
        return [{k: _out(v) for k, v in r.items()} for r in cur.fetchall()]

    def x(self, sql, args=()):
        return self.conn.execute(to_pg(sql), tuple(args))

    def emit(self, now, type_, contact_id=None, payload=None, priority=5, trace_id=None) -> int:
        r = self.conn.execute(
            "INSERT INTO events(organization_id,type,contact_id,payload,priority,trace_id,created_at) "
            "VALUES(%s,%s,%s,%s,%s,%s,%s) RETURNING id",
            (self.tenant, type_, contact_id, dumps(payload or {}), priority, trace_id or new_id("tr"), iso(now))).fetchone()
        return r["id"]

    def claim_event(self, now, worker, org=None):
        org_filter = "AND organization_id = %(org)s" if org else ""
        row = self.conn.execute(f"""
            UPDATE events SET status='running', locked_by=%(w)s, locked_at=%(now)s, attempts=attempts+1
            WHERE id = (
              SELECT id FROM events
              WHERE status='pending' AND (run_after IS NULL OR run_after <= %(now)s) {org_filter}
              ORDER BY priority, id
              FOR UPDATE SKIP LOCKED
              LIMIT 1)
            RETURNING *""", {"w": worker, "now": iso(now), "org": org}).fetchone()
        return {k: _out(v) for k, v in row.items()} if row else None

    @contextmanager
    def contact_lock(self, contact_id):
        """Session advisory lock per (team, contact). Never blocks: if another worker holds it, yield False."""
        if not contact_id:
            yield True
            return
        key = _lock_key("contact", self.tenant, contact_id)
        got = self.conn.execute("SELECT pg_try_advisory_lock(%s) AS ok", (key,)).fetchone()["ok"]
        try:
            yield got
        finally:
            if got:
                self.conn.execute("SELECT pg_advisory_unlock(%s)", (key,))

    @contextmanager
    def leader(self, name):
        key = _lock_key("leader", name)
        got = self.conn.execute("SELECT pg_try_advisory_lock(%s) AS ok", (key,)).fetchone()["ok"]
        try:
            yield got
        finally:
            if got:
                self.conn.execute("SELECT pg_advisory_unlock(%s)", (key,))

    def for_org(self, org):
        return PostgresDB(self.dsn, org, _conn=self.conn)

    def close(self):
        self.conn.close()
