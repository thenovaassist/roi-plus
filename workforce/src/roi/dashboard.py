"""`roi dashboard`: a live floor view of the agents working.

  roi dashboard --demo      endless synthetic leads through the real pipeline (watch it run 24/7)
  roi dashboard             live view of this tenant's real shadow runs (run `roi run` alongside)
  roi dashboard --record F  save one simulated day as a self-contained replay page

Local only: binds to 127.0.0.1. Stdlib HTTP server, no extra installs.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from urllib.parse import parse_qs, urlparse

from .config import tenant_dir

PAGE = resources.files("roi").joinpath("data/dashboard.html").read_text(encoding="utf-8")


def replay_page(events: list[dict], tz: str, note: str) -> str:
    data = json.dumps({"tz": tz, "note": note, "events": events}, ensure_ascii=False).replace("</", "<\\/")
    return PAGE.replace("/*__ROI_DATA__*/null", data)


def record(path: str, hours: int = 11, seed: int = 11):
    from .engine import Engine
    e = Engine(seed=seed)
    e.step(hours * 60)
    note = ("Recorded simulation: one day of synthetic leads run through the real ROI v0.1 pipeline in shadow mode. "
            "Names, messages and the agent roster are sample data.")
    html = replay_page(e.events(), e.ctx.policy.tz, note)
    open(path, "w", encoding="utf-8").write(html)
    e.sim.close()
    return len(e.events())


class _Demo:
    """The engine lives on its own thread (SQLite connections stay on the thread that made them);
    the web server only reads a copy of the event list."""

    def __init__(self, speed: float):
        self.speed = speed  # simulated minutes per real second
        self.cache: list[dict] = []
        self.lock = threading.Lock()
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        from .engine import Engine
        engine = Engine(seed=int(time.time()) % 100000)
        while True:
            engine.step(1)
            new = engine.events(len(self.cache))
            if new:
                with self.lock:
                    self.cache.extend(new)
            time.sleep(1.0 / self.speed)

    def events(self, since):
        with self.lock:
            return self.cache[since:since + 300]


def _real_events(tenant: str, since: int) -> list[dict]:
    db = tenant_dir(tenant) / "roi.db"
    if not db.exists():
        return []
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    rows = con.execute(
        "SELECT a.id, a.at, a.actor, a.contact_id, a.detail, c.first_name FROM audit a LEFT JOIN contacts c ON c.id=a.contact_id "
        "WHERE a.action='log' AND a.id>=? ORDER BY a.id LIMIT 500", (since,)).fetchall()
    con.close()
    return [{"i": r["id"], "t": r["at"], "a": r["actor"], "c": r["first_name"] or "", "k": r["contact_id"] or "",
             "m": json.loads(r["detail"] or "{}").get("msg", "")} for r in rows]


def serve(tenant: str, port: int = 8787, demo: bool = False, speed: float = 2.0):
    demo_src = _Demo(speed) if demo else None
    note = ("Demo: synthetic leads, real pipeline, shadow mode. Nothing reaches a client or agent."
            if demo else f"{tenant}: live shadow activity from roi.db.")

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body: bytes, ctype):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            u = urlparse(self.path)
            if u.path in ("/", "/index.html"):
                return self._send(200, PAGE.encode(), "text/html; charset=utf-8")
            if u.path == "/api/events":
                since = int(parse_qs(u.query).get("since", ["0"])[0])
                ev = demo_src.events(since) if demo_src else _real_events(tenant, since)
                return self._send(200, json.dumps({"events": ev, "note": note}).encode(), "application/json")
            return self._send(404, b"not found", "text/plain")

    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    print(f"ROI live floor: http://localhost:{port}  ({'demo' if demo else tenant})  Ctrl+C to stop")
    srv.serve_forever()
