"""
Open FUB to a real contact's text view, inspect every plausible input
element, and dump the relevant HTML so we can pick the right selector.

Run: python debug_text_dom.py
"""
import asyncio
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from playwright.async_api import async_playwright
from config import FUB_BASE_URL

# Use a real contact ID from your FUB
TEST_CONTACT_ID = 44996  # Sabrian Aranda — your own test contact

STATE_FILE = Path("browser_state/fub_session.json")


async def main():
    print(f"Opening FUB contact {TEST_CONTACT_ID} for DOM inspection...")
    pw = await async_playwright().start()
    browser = await pw.chromium.launch(headless=False)
    context = await browser.new_context(
        storage_state=str(STATE_FILE) if STATE_FILE.exists() else None,
        viewport={"width": 1400, "height": 900},
    )
    page = await context.new_page()

    url = f"{FUB_BASE_URL}/2/people/view/{TEST_CONTACT_ID}"
    print(f"Navigating to {url}")
    await page.goto(url, wait_until="domcontentloaded")
    await asyncio.sleep(5)  # let SPA hydrate

    print(f"Current URL: {page.url}")
    print()

    # ── Try to find and click the Text tab ──
    print("=" * 60)
    print("STEP 1: Find Text/Messages tab")
    print("=" * 60)
    tab_selectors = [
        'button:has-text("Text")',
        'a:has-text("Text")',
        'button:has-text("Texts")',
        'a:has-text("Texts")',
        'button:has-text("Messages")',
        'a:has-text("Messages")',
        '[role="tab"]:has-text("Text")',
        '[role="tab"]:has-text("Texts")',
        '[data-tab="text"]',
        '.text-tab',
        'a[href*="text"]',
    ]
    clicked_tab = False
    for sel in tab_selectors:
        try:
            elements = await page.query_selector_all(sel)
            if elements:
                print(f"  ✓ FOUND ({len(elements)}): {sel}")
                if not clicked_tab:
                    try:
                        await elements[0].click()
                        await asyncio.sleep(3)
                        print(f"     → clicked first match")
                        clicked_tab = True
                    except Exception as e:
                        print(f"     → click failed: {e}")
        except Exception as e:
            pass

    print()
    print("=" * 60)
    print("STEP 2: Inventory ALL input candidates on current page")
    print("=" * 60)

    # Inventory every plausible text input
    candidates = await page.evaluate("""
        () => {
            const results = [];
            // Real textareas
            document.querySelectorAll('textarea').forEach((el, i) => {
                results.push({
                    type: 'textarea',
                    index: i,
                    placeholder: el.placeholder || null,
                    name: el.name || null,
                    id: el.id || null,
                    classes: el.className || null,
                    visible: el.offsetParent !== null,
                    aria_label: el.getAttribute('aria-label'),
                    data_testid: el.getAttribute('data-testid'),
                });
            });
            // Contenteditable divs (modern rich-text inputs)
            document.querySelectorAll('[contenteditable="true"], [contenteditable=""]').forEach((el, i) => {
                results.push({
                    type: 'contenteditable',
                    index: i,
                    tag: el.tagName.toLowerCase(),
                    role: el.getAttribute('role'),
                    aria_label: el.getAttribute('aria-label'),
                    placeholder: el.getAttribute('data-placeholder') || el.getAttribute('placeholder'),
                    classes: el.className || null,
                    id: el.id || null,
                    data_testid: el.getAttribute('data-testid'),
                    visible: el.offsetParent !== null,
                });
            });
            // ARIA textboxes
            document.querySelectorAll('[role="textbox"]').forEach((el, i) => {
                results.push({
                    type: 'role-textbox',
                    index: i,
                    tag: el.tagName.toLowerCase(),
                    aria_label: el.getAttribute('aria-label'),
                    classes: el.className || null,
                    id: el.id || null,
                    data_testid: el.getAttribute('data-testid'),
                    visible: el.offsetParent !== null,
                });
            });
            // iframes (text input might be inside one)
            document.querySelectorAll('iframe').forEach((el, i) => {
                results.push({
                    type: 'iframe',
                    index: i,
                    src: el.src || null,
                    name: el.name || null,
                    id: el.id || null,
                    classes: el.className || null,
                });
            });
            return results;
        }
    """)

    print(f"\nFound {len(candidates)} candidate elements:")
    for c in candidates:
        print(f"  {c}")

    print()
    print("=" * 60)
    print("STEP 3: Inventory Send button candidates")
    print("=" * 60)
    send_candidates = await page.evaluate("""
        () => {
            const results = [];
            document.querySelectorAll('button').forEach((el, i) => {
                const text = (el.textContent || '').trim();
                if (/send/i.test(text) || /text/i.test(text)) {
                    results.push({
                        index: i,
                        text: text.slice(0, 50),
                        aria_label: el.getAttribute('aria-label'),
                        data_testid: el.getAttribute('data-testid'),
                        classes: el.className || null,
                        visible: el.offsetParent !== null,
                    });
                }
            });
            return results;
        }
    """)
    print(f"Found {len(send_candidates)} button candidates:")
    for c in send_candidates:
        print(f"  {c}")

    # Save the full page HTML for offline inspection
    html = await page.content()
    Path("logs").mkdir(exist_ok=True)
    out = Path("logs/fub_text_view_dump.html")
    out.write_text(html, encoding="utf-8")
    print(f"\nFull HTML dumped to: {out.absolute()}")

    # Screenshot
    shot = Path("logs/fub_text_view.png")
    await page.screenshot(path=str(shot), full_page=True)
    print(f"Screenshot saved to: {shot.absolute()}")

    print("\nLeaving browser open 20s so you can poke around...")
    await asyncio.sleep(20)

    await browser.close()
    await pw.stop()


if __name__ == "__main__":
    asyncio.run(main())
