"""FUB screen-sender: Courier's texting tool.

Sends a client text through Follow Up Boss's own texting screen, from a dedicated FUB user,
so the message goes out on the team's FUB number and lands on the lead's timeline.

It is a fixed script, not an agent: it never decides who to text or what to say. It receives
one Guardian-approved text, types it exactly, presses send, and confirms the text appears.
If anything looks different from what it expects, it stops and reports instead of improvising.

Setup (on the machine that will run ROI):
  pip install -e ".[browser]" && playwright install chromium
  roi fubui login            # opens a browser; log in as the dedicated user once (2FA included)
  roi fubui inspect --person 123   # screenshots a lead page so selectors can be confirmed
  roi fubui test --person 123 --text "Test from ROI"   # only works for numbers on fub_ui.safe_list
"""
from __future__ import annotations

import time
from datetime import datetime, timezone
from pathlib import Path

from .config import tenant_dir


class SenderError(Exception):
    pass


class FubUISender:
    def __init__(self, policy, headless: bool = True):
        self.p = policy
        self.cfg = policy.get("fub_ui", {})
        self.profile = tenant_dir(policy.tenant) / "fub_ui_profile"
        self.receipts = tenant_dir(policy.tenant) / "receipts"
        self.headless = headless
        self._pw = self._ctx = None

    # ---- browser lifecycle ----
    def _open(self):
        if self._ctx:
            return self._ctx
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            raise SenderError('Browser support missing: pip install -e ".[browser]" && playwright install chromium')
        self.profile.mkdir(parents=True, exist_ok=True)
        self._pw = sync_playwright().start()
        self._ctx = self._pw.chromium.launch_persistent_context(str(self.profile), headless=self.headless,
                                                                viewport={"width": 1400, "height": 900})
        return self._ctx

    def close(self):
        if self._ctx:
            self._ctx.close()
        if self._pw:
            self._pw.stop()
        self._ctx = self._pw = None

    def url_for(self, person_id) -> str:
        base = self.cfg.get("base_url", "https://app.followupboss.com").rstrip("/")
        return self.cfg.get("person_url", "{base_url}/2/people/view/{person_id}").format(base_url=base, person_id=person_id)

    def login(self):
        """Headed browser for a human to log in once. The session is kept in the tenant's profile folder."""
        self.headless = False
        ctx = self._open()
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(self.cfg.get("base_url", "https://app.followupboss.com"))
        input("Log in to Follow Up Boss as the dedicated ROI user in the browser window, then press Enter here... ")
        self.close()

    def inspect(self, person_id) -> str:
        ctx = self._open()
        page = ctx.new_page()
        page.goto(self.url_for(person_id), timeout=self._timeout())
        page.wait_for_timeout(2500)
        self.receipts.mkdir(parents=True, exist_ok=True)
        shot = self.receipts / f"inspect_{person_id}.png"
        page.screenshot(path=str(shot), full_page=True)
        page.close()
        return str(shot)

    def _timeout(self) -> int:
        return int(self.cfg.get("page_timeout_seconds", 25)) * 1000

    # ---- the one job ----
    def send(self, person_id, text: str, ref: str) -> dict:
        sel = self.cfg.get("selectors", {})
        ctx = self._open()
        page = ctx.new_page()
        shot = None
        try:
            page.goto(self.url_for(person_id), timeout=self._timeout())
            if "login" in page.url.lower() or "sign" in page.url.lower():
                raise SenderError("FUB session expired: run `roi fubui login`")
            if sel.get("open_composer"):
                page.locator(sel["open_composer"]).first.click(timeout=self._timeout())
            box = page.locator(sel["textbox"]).first
            box.wait_for(state="visible", timeout=self._timeout())
            box.fill(text)
            if box.input_value() != text:
                raise SenderError("Text box content does not match the approved text; nothing sent")
            page.locator(sel["send_button"]).first.click(timeout=self._timeout())
            verified = False
            if self.cfg.get("verify_on_timeline", True):
                try:
                    page.get_by_text(text[:60], exact=False).last.wait_for(state="visible", timeout=self._timeout())
                    verified = True
                except Exception:
                    verified = False
            if self.cfg.get("screenshot_receipts", True):
                self.receipts.mkdir(parents=True, exist_ok=True)
                shot = str(self.receipts / f"{ref}.png")
                page.screenshot(path=shot)
            return {"status": "sent" if verified else "unknown", "screenshot": shot,
                    "at": datetime.now(timezone.utc).isoformat()}
        finally:
            page.close()


def pace_ok(ctx) -> tuple[bool, str]:
    """Steady sending pace for the screen-sender (deliverability and FUB stability)."""
    cfg = ctx.policy.get("fub_ui", {})
    rows = ctx.db.q("SELECT at FROM outbox WHERE organization_id=? AND capability='client_message' AND status IN ('sent','unknown') "
                    "ORDER BY at DESC LIMIT 400", (ctx.db.tenant,))
    from .util import parse
    times = [parse(r["at"]) for r in rows]
    now = ctx.now
    if times and (now - times[0]).total_seconds() < cfg.get("min_seconds_between_sends", 45):
        return False, "PACE_MIN_GAP"
    if sum(1 for t in times if (now - t).total_seconds() < 3600) >= cfg.get("max_per_hour", 40):
        return False, "PACE_HOUR"
    if sum(1 for t in times if (now - t).total_seconds() < 86400) >= cfg.get("max_per_day", 200):
        return False, "PACE_DAY"
    return True, ""


def safe_to_send(ctx, contact) -> tuple[bool, str]:
    """While the tenant is not fully live, only safe-list numbers can be texted."""
    if ctx.policy.mode == "live":
        return True, ""
    safe = set(ctx.policy.get("fub_ui.safe_list", []) or [])
    if contact["phone"] in safe:
        return True, ""
    return False, "NOT_ON_SAFE_LIST"
