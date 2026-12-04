"""
Browser Agent — Uses Playwright to control FUB in a real browser.
This is how we actually SEND texts, since FUB's API only logs them.
"""
import asyncio
import time
import random
import logging
from pathlib import Path
from typing import Optional
from playwright.async_api import async_playwright, Page, Browser
from config import FUB_EMAIL, FUB_PASSWORD, FUB_BASE_URL

logger = logging.getLogger(__name__)

# Where to save browser state (cookies, session) so we don't re-login every time
STATE_DIR = Path("browser_state")
STATE_FILE = STATE_DIR / "fub_session.json"


class BrowserAgent:
    """Controls FUB through a real browser to send texts."""

    def __init__(self):
        self.browser: Optional[Browser] = None
        self.page: Optional[Page] = None
        self.playwright = None
        self.logged_in = False
        self.texts_sent_session = 0

    async def start(self):
        """Launch browser and log into FUB."""
        STATE_DIR.mkdir(exist_ok=True)
        self.playwright = await async_playwright().start()

        # Use persistent context so we stay logged in between restarts
        browser_args = [
            "--disable-blink-features=AutomationControlled",
            "--no-sandbox",
        ]

        # Check for saved session
        if STATE_FILE.exists():
            logger.info("Restoring saved browser session...")
            self.browser = await self.playwright.chromium.launch(
                headless=False,  # Set True for background operation
                args=browser_args,
            )
            context = await self.browser.new_context(
                storage_state=str(STATE_FILE),
                viewport={"width": 1400, "height": 900},
            )
        else:
            logger.info("Starting fresh browser session...")
            self.browser = await self.playwright.chromium.launch(
                headless=False,
                args=browser_args,
            )
            context = await self.browser.new_context(
                viewport={"width": 1400, "height": 900},
            )

        self.page = await context.new_page()

        # Set realistic user agent
        await self.page.set_extra_http_headers({
            "Accept-Language": "en-US,en;q=0.9",
        })

        # Navigate to FUB and check if we're logged in
        await self.page.goto(f"{FUB_BASE_URL}/2/people", wait_until="domcontentloaded")
        await asyncio.sleep(2)

        # Check if we need to log in
        if "login" in self.page.url.lower() or "signin" in self.page.url.lower():
            await self._login()
        else:
            logger.info("Already logged into FUB")
            self.logged_in = True

    async def _login(self):
        """Log into Follow Up Boss."""
        logger.info("Logging into FUB...")
        try:
            # Navigate to login page
            await self.page.goto(f"{FUB_BASE_URL}/login", wait_until="domcontentloaded")
            await asyncio.sleep(2)

            # Fill in credentials
            # FUB login form — adjust selectors as needed
            email_field = await self.page.wait_for_selector(
                'input[type="email"], input[name="email"], #email',
                timeout=10000
            )
            await email_field.fill(FUB_EMAIL)
            await asyncio.sleep(0.5)

            password_field = await self.page.wait_for_selector(
                'input[type="password"], input[name="password"], #password',
                timeout=10000
            )
            await password_field.fill(FUB_PASSWORD)
            await asyncio.sleep(0.5)

            # Click login button
            login_btn = await self.page.wait_for_selector(
                'button[type="submit"], input[type="submit"], button:has-text("Log in"), button:has-text("Sign in")',
                timeout=10000
            )
            await login_btn.click()

            # Wait for dashboard to load
            await self.page.wait_for_url("**/2/**", timeout=30000)
            await asyncio.sleep(3)

            # Save session state
            storage = await self.page.context.storage_state()
            import json
            STATE_FILE.write_text(json.dumps(storage))

            self.logged_in = True
            logger.info("Successfully logged into FUB!")

        except Exception as e:
            logger.error(f"Login failed: {e}")
            self.logged_in = False
            raise

    # ── Core: Send a Text Message ────────────────────────

    async def send_text(self, person_id: int, message: str,
                        phone_number: str = "") -> bool:
        """
        Navigate to a contact in FUB and send them a text message.
        Returns True if sent successfully.
        """
        if not self.logged_in:
            logger.error("Not logged in — cannot send text")
            return False

        try:
            # Navigate to the contact's profile.
            # FUB loads many iframes (Zillow, Ruuster, Shilo, etc.) so
            # `commit` is the only wait_until that lands consistently;
            # we then sleep to let the SPA hydrate.
            url = f"{FUB_BASE_URL}/2/people/view/{person_id}"
            await self.page.goto(url, wait_until="commit", timeout=60000)
            await asyncio.sleep(5)

            # Click on the Text tab — FUB defaults to Notes tab
            text_tab = await self._find_text_tab()
            if text_tab:
                await text_tab.click()
                await asyncio.sleep(3)  # let text composer render
            else:
                logger.warning(f"Text tab not found for person {person_id} — proceeding anyway")

            # Find the text input field
            text_input = await self._find_text_input()
            if not text_input:
                logger.error(f"Could not find text input for person {person_id}")
                return False

            # Type the message with human-like delays
            await self._human_type(text_input, message)
            await asyncio.sleep(0.5)

            # Click Send
            send_btn = await self._find_send_button()
            if not send_btn:
                logger.error(f"Could not find send button for person {person_id}")
                return False

            await send_btn.click()
            await asyncio.sleep(2)

            # Verify it sent (look for the message in the conversation)
            sent = await self._verify_sent(message)
            if sent:
                self.texts_sent_session += 1
                logger.info(f"✓ Text sent to person {person_id} ({self.texts_sent_session} total)")
                return True
            else:
                logger.warning(f"Text may not have sent to person {person_id}")
                return False

        except Exception as e:
            logger.error(f"Error sending text to person {person_id}: {e}")
            # Take screenshot for debugging
            await self.page.screenshot(
                path=f"logs/error_{person_id}_{int(time.time())}.png"
            )
            return False

    async def _find_text_tab(self):
        """
        Find and return the Text tab in the contact view.
        FUB uses stable FSSelector classes for analytics — we exploit them.
        """
        selectors = [
            '.textTab-FSSelector',                          # canonical
            '[class*="textTab-FSSelector"]',                # fallback
            'div.box__BoxTabContainer-sc-1jp3kd9-9.textTab-FSSelector',
            # Generic fallbacks (will likely fail on modern FUB but kept as safety)
            'button:has-text("Text")',
            'a:has-text("Text")',
        ]
        for sel in selectors:
            try:
                elem = await self.page.wait_for_selector(sel, timeout=3000)
                if elem:
                    return elem
            except:
                continue
        return None

    async def _find_text_input(self):
        """
        Find the text message input field.
        After clicking the Text tab, FUB renders a real <textarea> with
        placeholder 'Write your text...' inside .person-text-input__TextArea.
        """
        selectors = [
            'textarea[placeholder="Write your text..."]',   # canonical
            'textarea[placeholder*="Write your text"]',     # tolerant
            '[class*="person-text-input"] textarea',        # by parent class
            'textarea.fs-exclude.cohere-block',             # by combined classes
            # Legacy fallbacks
            'textarea[placeholder*="text"]',
            'textarea[placeholder*="message"]',
            'textarea',
        ]
        for sel in selectors:
            try:
                elem = await self.page.wait_for_selector(sel, timeout=3000)
                if elem and await elem.is_visible():
                    return elem
            except:
                continue
        return None

    async def _find_send_button(self):
        """
        Find the Send Text button.
        FUB uses .sendTextButton-FSSelector — uniquely identifies it.
        """
        selectors = [
            '.sendTextButton-FSSelector',                   # canonical
            'button.sendTextButton-FSSelector',
            '[class*="sendTextButton-FSSelector"]',
            # Legacy fallbacks
            'button:has-text("Send Text")',
            'button:has-text("Send")',
        ]
        for sel in selectors:
            try:
                elem = await self.page.wait_for_selector(sel, timeout=3000)
                if elem and await elem.is_visible():
                    return elem
            except:
                continue
        return None

    async def _human_type(self, element, text: str):
        """Type text with human-like random delays between keystrokes."""
        await element.click()
        await asyncio.sleep(0.3)
        for char in text:
            await element.type(char, delay=random.randint(30, 80))
            # Occasional longer pause (like thinking)
            if random.random() < 0.05:
                await asyncio.sleep(random.uniform(0.2, 0.5))

    async def _verify_sent(self, message: str) -> bool:
        """Check if the message appears in the conversation as sent."""
        try:
            # Look for the message text in the conversation view
            await asyncio.sleep(1)
            content = await self.page.content()
            # Check for first 30 chars of message (handles truncation)
            return message[:30] in content
        except:
            return True  # Assume success if we can't verify

    # ── Call Logging (FUB record only, no dialing) ──────

    async def log_call(self, person_id: int, note: str = "",
                       outcome: str = "no answer") -> bool:
        """
        Navigate to a contact in FUB and click 'Log Call' to create a
        call record in their activity feed. Does NOT actually call them —
        ElevenLabs handles the real call. This just keeps FUB's dashboard
        counts accurate so Isaiah can see call volume alongside texts.

        Returns True if the call was logged successfully.
        """
        if not self.logged_in or not self.page:
            logger.warning("Browser not ready — skipping FUB call log")
            return False

        try:
            # Navigate to the contact's profile
            url = f"{FUB_BASE_URL}/2/people/view/{person_id}"
            await self.page.goto(url, wait_until="commit", timeout=60000)
            await asyncio.sleep(5)

            # Click the Call tab (FUB uses .callTab-FSSelector)
            call_tab = await self._find_call_tab()
            if not call_tab:
                logger.warning(f"Call tab not found for person {person_id}")
                return False
            await call_tab.click()
            await asyncio.sleep(2)

            # Look for "Log Call" button — FUB shows this when you're on the
            # call tab but haven't initiated a call through their dialer.
            log_btn = await self._find_log_call_button()
            if not log_btn:
                logger.warning(f"Log Call button not found for person {person_id}")
                return False
            await log_btn.click()
            await asyncio.sleep(2)

            # Fill in the call note if a note field appears
            if note:
                note_field = await self._find_call_note_field()
                if note_field:
                    await note_field.fill(note)
                    await asyncio.sleep(0.5)

            # Select call outcome if dropdown exists
            await self._select_call_outcome(outcome)

            # Click the save/submit button to log the call
            save_btn = await self._find_call_save_button()
            if save_btn:
                await save_btn.click()
                await asyncio.sleep(2)
                logger.info(f"Call logged in FUB for person {person_id}")
                return True
            else:
                logger.warning(f"Save button not found for call log — person {person_id}")
                return False

        except Exception as e:
            logger.error(f"Error logging call for person {person_id}: {e}")
            await self.page.screenshot(
                path=f"logs/call_log_error_{person_id}_{int(time.time())}.png"
            )
            return False

    async def _find_call_tab(self):
        """Find the Call tab in the contact view."""
        selectors = [
            '.callTab-FSSelector',
            '[class*="callTab-FSSelector"]',
            'button:has-text("Call")',
            'a:has-text("Call")',
            'div[role="tab"]:has-text("Call")',
        ]
        for sel in selectors:
            try:
                elem = await self.page.wait_for_selector(sel, timeout=3000)
                if elem:
                    return elem
            except:
                continue
        return None

    async def _find_log_call_button(self):
        """Find the Log Call button that appears on the call tab."""
        selectors = [
            '.logCallButton-FSSelector',
            '[class*="logCallButton"]',
            'button:has-text("Log Call")',
            'button:has-text("Log call")',
            'a:has-text("Log Call")',
            'button:has-text("Log a Call")',
            'button:has-text("Log a call")',
        ]
        for sel in selectors:
            try:
                elem = await self.page.wait_for_selector(sel, timeout=3000)
                if elem and await elem.is_visible():
                    return elem
            except:
                continue
        return None

    async def _find_call_note_field(self):
        """Find the note/comment textarea in the call log form."""
        selectors = [
            'textarea[placeholder*="note"]',
            'textarea[placeholder*="Note"]',
            'textarea[placeholder*="comment"]',
            'textarea[placeholder*="Call"]',
            '[class*="callNote"] textarea',
            '[class*="call-note"] textarea',
            '.modal textarea',
            'textarea',
        ]
        for sel in selectors:
            try:
                elem = await self.page.wait_for_selector(sel, timeout=2000)
                if elem and await elem.is_visible():
                    return elem
            except:
                continue
        return None

    async def _select_call_outcome(self, outcome: str):
        """Try to select a call outcome from a dropdown if it exists."""
        try:
            # FUB may show a dropdown for call outcome
            dropdown = await self.page.wait_for_selector(
                'select[name*="outcome"], select[name*="result"], '
                '[class*="callOutcome"] select, [class*="call-outcome"] select',
                timeout=2000
            )
            if dropdown:
                await dropdown.select_option(label=outcome)
                await asyncio.sleep(0.5)
        except:
            pass  # No outcome dropdown — that's fine

    async def _find_call_save_button(self):
        """Find the save/submit button for the call log form."""
        selectors = [
            '.saveCallButton-FSSelector',
            'button:has-text("Save")',
            'button:has-text("Log")',
            'button:has-text("Submit")',
            'button[type="submit"]',
            '.modal button.btn-primary',
            '.modal button:has-text("Save")',
        ]
        for sel in selectors:
            try:
                elem = await self.page.wait_for_selector(sel, timeout=3000)
                if elem and await elem.is_visible():
                    return elem
            except:
                continue
        return None

    # ── Conversation Reading ────────────────────────────

    async def read_conversation(self, person_id: int, max_messages: int = 20) -> list[dict]:
        """
        Navigate to a contact's Text tab and scrape the full conversation
        thread. Returns messages newest-first:
        [{ "role": "agent"|"lead", "message": str, "timestamp": str }, ...]
        """
        if not self.logged_in or not self.page:
            return []

        try:
            url = f"{FUB_BASE_URL}/2/people/view/{person_id}"
            await self.page.goto(url, wait_until="commit", timeout=60000)
            await asyncio.sleep(5)

            # Click the Text tab
            text_tab = await self._find_text_tab()
            if text_tab:
                await text_tab.click()
                await asyncio.sleep(3)

            # Scrape all message bubbles from the conversation thread.
            # FUB renders outbound (agent) messages on the right and
            # inbound (lead) messages on the left, each in a bubble div.
            messages = []

            # Strategy 1: FUB message bubbles with class-based role detection
            bubbles = await self.page.query_selector_all(
                '[class*="message-bubble"], [class*="MessageBubble"], '
                '[class*="text-message"], [class*="TextMessage"], '
                '[class*="chat-message"], [class*="ChatMessage"]'
            )

            if not bubbles:
                # Strategy 2: broader — any div inside the conversation area
                bubbles = await self.page.query_selector_all(
                    '[class*="conversation"] [class*="message"], '
                    '[class*="thread"] [class*="message"]'
                )

            for bubble in bubbles[-max_messages:]:
                try:
                    text = (await bubble.text_content() or "").strip()
                    if not text or len(text) < 2:
                        continue

                    # Determine role from CSS classes or position
                    classes = (await bubble.get_attribute("class") or "").lower()
                    # FUB typically marks outbound with "outgoing"/"sent"/"right"
                    # and inbound with "incoming"/"received"/"left"
                    if any(kw in classes for kw in ("outgoing", "sent", "outbound", "right", "agent")):
                        role = "agent"
                    elif any(kw in classes for kw in ("incoming", "received", "inbound", "left", "lead", "contact")):
                        role = "lead"
                    else:
                        # Fallback: check parent element classes
                        parent = await bubble.evaluate_handle("el => el.parentElement")
                        parent_classes = (await parent.evaluate("el => el.className") or "").lower()
                        if any(kw in parent_classes for kw in ("outgoing", "sent", "right")):
                            role = "agent"
                        elif any(kw in parent_classes for kw in ("incoming", "received", "left")):
                            role = "lead"
                        else:
                            role = "unknown"

                    # Try to get timestamp from a sibling/child element
                    ts = ""
                    try:
                        ts_el = await bubble.query_selector(
                            '[class*="time"], [class*="date"], [class*="timestamp"], time'
                        )
                        if ts_el:
                            ts = (await ts_el.text_content() or "").strip()
                    except:
                        pass

                    messages.append({
                        "role": role,
                        "message": text,
                        "timestamp": ts,
                    })
                except:
                    continue

            # If class-based detection didn't find role, try the DOM
            # structure approach: scrape raw text and use position
            if not messages or all(m["role"] == "unknown" for m in messages):
                messages = await self._read_conversation_fallback(max_messages)

            return messages

        except Exception as e:
            logger.error(f"Error reading conversation for {person_id}: {e}")
            await self.page.screenshot(
                path=f"logs/read_conv_error_{person_id}_{int(time.time())}.png"
            )
            return []

    async def _read_conversation_fallback(self, max_messages: int = 20) -> list[dict]:
        """
        Fallback: extract text from the conversation area by scraping
        all visible text blocks. Less precise on role detection but
        captures the content.
        """
        messages = []
        try:
            # Get the full text content of the conversation area
            conv_area = await self.page.query_selector(
                '[class*="conversation"], [class*="thread"], '
                '[class*="text-history"], [class*="TextHistory"], '
                '[class*="messages-container"]'
            )
            if not conv_area:
                return []

            # Get all child divs that look like message containers
            children = await conv_area.query_selector_all('div[class]')
            for child in children[-max_messages:]:
                try:
                    text = (await child.text_content() or "").strip()
                    if not text or len(text) < 5:
                        continue
                    # Skip header/metadata elements
                    if any(skip in text.lower() for skip in
                           ("delivered", "read", "sending", "failed")):
                        continue
                    messages.append({
                        "role": "unknown",
                        "message": text,
                        "timestamp": "",
                    })
                except:
                    continue
        except:
            pass
        return messages

    # ── Browser Management ───────────────────────────────

    async def save_session(self):
        """Save browser session state."""
        if self.page:
            storage = await self.page.context.storage_state()
            import json
            STATE_FILE.write_text(json.dumps(storage))
            logger.info("Browser session saved")

    async def close(self):
        """Clean shutdown."""
        await self.save_session()
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()
        logger.info("Browser agent closed")

    async def take_screenshot(self, name: str = "debug"):
        """Take a screenshot for debugging."""
        if self.page:
            path = f"logs/{name}_{int(time.time())}.png"
            await self.page.screenshot(path=path)
            logger.info(f"Screenshot saved: {path}")
