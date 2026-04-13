"""
Round 2: find the actual Text tab, click it, then dump everything in the
composer area afterward.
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

TEST_CONTACT_ID = 44996
STATE_FILE = Path("browser_state/fub_session.json")


async def main():
    pw = await async_playwright().start()
    browser = await pw.chromium.launch(headless=False)
    context = await browser.new_context(
        storage_state=str(STATE_FILE) if STATE_FILE.exists() else None,
        viewport={"width": 1400, "height": 900},
    )
    page = await context.new_page()
    await page.goto(f"{FUB_BASE_URL}/2/people/view/{TEST_CONTACT_ID}",
                    wait_until="commit", timeout=60000)
    await asyncio.sleep(8)  # let SPA hydrate

    # ── INVENTORY: Find every element with text "Text" near the top of the page ──
    print("=" * 60)
    print("STEP 1: Find ANY element with 'Text' label in composer area")
    print("=" * 60)
    candidates = await page.evaluate("""
        () => {
            const results = [];
            // Look at all elements in the top half of the page
            const all = document.querySelectorAll('button, a, div, span, li, [role="tab"], [role="button"]');
            for (const el of all) {
                const text = (el.textContent || '').trim();
                // Match short labels (avoid huge containers)
                if (text === 'Text' || text === 'Texts' || text === 'SMS' || text === 'Message' || text === 'Messages') {
                    const rect = el.getBoundingClientRect();
                    if (rect.top < 600 && rect.width < 300 && rect.height < 100) {
                        results.push({
                            tag: el.tagName.toLowerCase(),
                            text: text,
                            classes: el.className || null,
                            id: el.id || null,
                            role: el.getAttribute('role'),
                            data_testid: el.getAttribute('data-testid'),
                            aria_label: el.getAttribute('aria-label'),
                            x: Math.round(rect.x),
                            y: Math.round(rect.y),
                            width: Math.round(rect.width),
                            height: Math.round(rect.height),
                        });
                    }
                }
            }
            return results;
        }
    """)
    print(f"Found {len(candidates)} 'Text/SMS/Message' candidates near top:")
    for c in candidates:
        print(f"  {c}")

    # ── Try to click the most likely Text tab ──
    print()
    print("=" * 60)
    print("STEP 2: Click the most likely Text tab")
    print("=" * 60)

    # Force-click the text tab using its unique FSSelector class
    print("  Trying: .textTab-FSSelector (unique FUB class for text tab)")
    try:
        await page.click('.textTab-FSSelector', timeout=5000)
        print("     ✓ Clicked")
        await asyncio.sleep(3)
    except Exception as e:
        print(f"     ✗ {e}")


    # ── Now inspect the composer area ──
    print()
    print("=" * 60)
    print("STEP 3: Inspect composer area (after clicking Text)")
    print("=" * 60)

    inputs = await page.evaluate("""
        () => {
            const results = [];
            // Find all visible inputs in the top portion of the page
            const editors = document.querySelectorAll('[contenteditable="true"], [contenteditable=""], textarea, [role="textbox"]');
            for (const el of editors) {
                const rect = el.getBoundingClientRect();
                if (rect.top < 600 && el.offsetParent !== null) {
                    results.push({
                        tag: el.tagName.toLowerCase(),
                        contenteditable: el.getAttribute('contenteditable'),
                        role: el.getAttribute('role'),
                        classes: el.className || null,
                        id: el.id || null,
                        data_testid: el.getAttribute('data-testid'),
                        aria_label: el.getAttribute('aria-label'),
                        placeholder: el.getAttribute('data-placeholder') || el.getAttribute('placeholder'),
                        x: Math.round(rect.x),
                        y: Math.round(rect.y),
                        width: Math.round(rect.width),
                        height: Math.round(rect.height),
                    });
                }
            }
            return results;
        }
    """)
    print(f"Found {len(inputs)} visible input elements in top area:")
    for i in inputs:
        print(f"  {i}")

    # ── Find ALL buttons in the composer area ──
    print()
    buttons = await page.evaluate("""
        () => {
            const results = [];
            const btns = document.querySelectorAll('button, [role="button"], a.btn, input[type="submit"]');
            for (const el of btns) {
                const rect = el.getBoundingClientRect();
                if (rect.top < 600 && rect.top > 0 && el.offsetParent !== null) {
                    const text = (el.textContent || '').trim().slice(0, 40);
                    results.push({
                        tag: el.tagName.toLowerCase(),
                        text: text,
                        classes: (el.className || '').slice(0, 80),
                        data_testid: el.getAttribute('data-testid'),
                        aria_label: el.getAttribute('aria-label'),
                        type: el.getAttribute('type'),
                        x: Math.round(rect.x),
                        y: Math.round(rect.y),
                        w: Math.round(rect.width),
                        h: Math.round(rect.height),
                    });
                }
            }
            return results;
        }
    """)
    print(f"Found {len(buttons)} visible buttons in top area:")
    for b in buttons:
        print(f"  {b}")

    # Take a fresh screenshot of just the top area
    await page.screenshot(path="logs/fub_after_text_click.png", clip={"x": 0, "y": 0, "width": 1400, "height": 600})
    print(f"\nScreenshot of top area saved to logs/fub_after_text_click.png")

    print("\nLeaving browser open 15s...")
    await asyncio.sleep(15)
    await browser.close()
    await pw.stop()


if __name__ == "__main__":
    asyncio.run(main())
