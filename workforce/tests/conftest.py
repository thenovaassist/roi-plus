"""Run the whole suite on SQLite (default) or on Postgres.

    ROI_TEST_DSN=postgresql://postgres@/roi_test?host=/tmp/pg&port=5433 pytest

With a DSN, the workforce migration is applied once, each test starts from empty tables,
and every Sim in the suite talks to Postgres instead of SQLite.
"""
import os
from pathlib import Path

import pytest

DSN = os.environ.get("ROI_TEST_DSN")
ROOT = Path(__file__).resolve().parents[2]
TEAMS = ["lightbourn-group", "desert-homes", "team-a", "team-b"]
TABLES = ["work_items", "agent_calls", "consent", "suppression", "compliance_decisions", "prompt_versions", "experiments",
          "census_labels", "outreach_list", "day_plans", "number_health", "cma_reports", "mls_listings", "crm_profile", "crm_map", "outreach_runs", "usage", "audit", "switches", "seen", "offers", "handoffs", "outbox", "proposals",
          "events", "facts", "messages", "contacts"]


def _connect():
    import psycopg
    return psycopg.connect(DSN, autocommit=True)


@pytest.fixture(scope="session", autouse=True)
def _postgres_schema():
    if not DSN:
        yield
        return
    with _connect() as c:
        c.execute((Path(__file__).parent / "sql" / "bare_postgres_stub.sql").read_text())
        c.execute((ROOT / "supabase" / "migrations" / "00010_workforce.sql").read_text())
        c.execute((ROOT / "supabase" / "migrations" / "00012_workforce_crm_profile.sql").read_text())
        c.execute((ROOT / "supabase" / "migrations" / "00013_workforce_mls_listings.sql").read_text())
        c.execute((ROOT / "supabase" / "migrations" / "00014_workforce_cma.sql").read_text())
        c.execute((ROOT / "supabase" / "migrations" / "00016_workforce_oversight.sql").read_text())
        c.execute((ROOT / "supabase" / "migrations" / "00017_workforce_work_items.sql").read_text())
        for slug in TEAMS:
            c.execute("INSERT INTO public.organizations(name, slug) VALUES (%s, %s) ON CONFLICT (slug) DO NOTHING",
                      (slug, slug))
    os.environ["ROI_SIM_DB"] = DSN
    yield
    os.environ.pop("ROI_SIM_DB", None)


@pytest.fixture(autouse=True)
def _clean_tables(request):
    if DSN:
        with _connect() as c:
            c.execute("TRUNCATE " + ", ".join(f"workforce.{t}" for t in TABLES) + " RESTART IDENTITY CASCADE")
    yield
    if DSN and not request.node.get_closest_marker("allow_dead_letters"):
        # On SQLite a failed event is easy to miss; on Postgres we check every test for silent failures.
        with _connect() as c:
            dead = c.execute("SELECT type, error FROM workforce.events WHERE status='dead_letter'").fetchall()
        assert not dead, f"events failed silently (dead_letter): {dead[:3]}"


@pytest.fixture
def pg_dsn():
    if not DSN:
        pytest.skip("set ROI_TEST_DSN to run Postgres-only tests")
    return DSN


@pytest.fixture
def s():
    """A fresh simulator: fixed clock, shadow mode, SQLite in memory (or Postgres with ROI_TEST_DSN)."""
    from roi import sim
    x = sim.Sim()
    yield x
    x.close()
