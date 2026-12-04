"""
One-shot test: send a real text via browser_agent.send_text() to test contact 44996.
Verifies the new selectors work end-to-end.
"""
import asyncio
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from browser_agent import BrowserAgent

TEST_CONTACT_ID = 44996  # Sabrian Aranda — your own number
TEST_MESSAGE = "hey just testing the text path, please ignore"


async def main():
    print("=" * 60)
    print("BROWSER TEXT SEND TEST")
    print("=" * 60)

    browser = BrowserAgent()
    print("\nStarting browser...")
    await browser.start()

    if not browser.logged_in:
        print("FAIL: not logged in")
        return

    print(f"✓ Logged in")
    print(f"\nSending test text to person {TEST_CONTACT_ID}...")
    print(f"Message: {TEST_MESSAGE!r}")
    success = await browser.send_text(
        person_id=TEST_CONTACT_ID,
        message=TEST_MESSAGE,
        phone_number="(915) 760-9407",
    )

    if success:
        print("\n✓ TEXT SEND TEST PASSED")
        print("Check your phone for the message.")
    else:
        print("\n✗ TEXT SEND FAILED — check screenshots in logs/")

    print("\nClosing browser in 5s...")
    await asyncio.sleep(5)
    await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
