"""
One-shot integration test: fetch test contact 44996 from FUB, place a voice
call via the same _place_voice_call flow main.py uses, then poll
_drain_voice_results until the call completes and the transcript lands as a
FUB note.

This bypasses FUB smart list configuration so we can verify the end-to-end
voice flow works regardless of list setup.
"""
import asyncio
import logging
import sys
import time

# Reconfigure stdout to UTF-8 for Windows
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

from main import ProspectingAgent

TEST_CONTACT_ID = 44996  # Sabrian Raymond Aranda — phone +19157609407


async def main():
    print("=" * 60)
    print("VOICE INTEGRATION DRY RUN")
    print("=" * 60)

    agent = ProspectingAgent()
    if not agent.voice:
        print("FAIL: voice agent disabled — check .env")
        return

    print(f"\nFetching test contact {TEST_CONTACT_ID} from FUB...")
    lead = agent.fub.get_person(TEST_CONTACT_ID)
    if not lead:
        print(f"FAIL: contact {TEST_CONTACT_ID} not found in FUB")
        return

    phone = lead.best_phone
    print(f"  ✓ {lead.full_name}")
    print(f"  ✓ phone: {phone.number if phone else '(none)'}")
    print(f"  ✓ source: {lead.source}")
    print(f"  ✓ stage: {lead.stage}")

    if not phone:
        print("FAIL: contact has no textable phone")
        return

    personalization = agent.engine.extract_personalization(lead)
    print(f"\n  personalization keys: {list(personalization.keys())}")

    print("\nPlacing voice call (reason=hot_inquiry)...")
    placed = await agent._place_voice_call(
        lead, personalization, reason="hot_inquiry"
    )
    if not placed:
        print("FAIL: _place_voice_call returned False")
        return

    print(f"  ✓ Call placed")
    print(f"  ✓ pending_voice_calls: {agent.pending_voice_calls}")

    print("\nWaiting for call to complete + drain...")
    print("  (pick up the call, talk briefly, then hang up — drain polls every ~10s)")

    # Poll the drain loop until pending_voice_calls is empty
    max_wait = 300  # 5 minutes
    start = time.time()
    while agent.pending_voice_calls and (time.time() - start) < max_wait:
        # Force the drain interval to 0 so we poll on every loop
        agent._last_voice_drain = 0.0
        await agent._drain_voice_results()
        if not agent.pending_voice_calls:
            break
        await asyncio.sleep(10)

    if agent.pending_voice_calls:
        print(f"\n  ⏱  Timeout — call still pending after {max_wait}s")
        print(f"     pending: {agent.pending_voice_calls}")
        return

    print(f"\n  ✓ Drained successfully")
    print(f"  ✓ voice_calls_placed: {agent.stats.voice_calls_placed}")
    print(f"  ✓ voice_calls_completed: {agent.stats.voice_calls_completed}")
    print(f"  ✓ voice_appointments: {agent.stats.voice_appointments}")
    print()
    print("=" * 60)
    print("DRY RUN PASSED")
    print("=" * 60)
    print()
    print(f"Check the contact at:")
    print(f"  https://brianburds.followupboss.com/2/people/view/{TEST_CONTACT_ID}")
    print(f"You should see:")
    print(f"  - A logged call record")
    print(f"  - A note with the full call transcript")


if __name__ == "__main__":
    asyncio.run(main())
