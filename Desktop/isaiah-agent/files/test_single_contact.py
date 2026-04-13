"""
Test run: send to a single phone number through the full pipeline.
Usage: python test_single_contact.py 9152035396
"""
import asyncio
import sys
import logging
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

Path("logs").mkdir(exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("test")

from config import AGENT_MODE, DAILY_TEXT_LIMIT, VOICE_DAILY_CALL_LIMIT
from fub_api import FUBClient
from decision_engine import DecisionEngine
from message_composer import MessageComposer
from browser_agent import BrowserAgent
from voice_agent import VoiceAgent, VoiceAgentError
import system_brain
import activity_logger as activity


async def main():
    phone = sys.argv[1] if len(sys.argv) > 1 else "9152035396"
    phone_clean = phone.replace("-", "").replace("(", "").replace(")", "").replace(" ", "")

    print("=" * 60)
    print(f"  TEST RUN — Single Contact")
    print(f"  Phone: {phone}")
    print(f"  Mode:  {AGENT_MODE.upper()}")
    print("=" * 60)

    # Connect to FUB
    fub = FUBClient()
    me = fub.get_me()
    if not me:
        print("FUB connection failed")
        return
    print(f"FUB connected as: {me.get('name')}")

    # Search for contact by phone
    print(f"\nSearching for {phone} in FUB...")
    people = fub.get_people(limit=5, phone=phone_clean)
    if not people:
        print(f"No contact found with phone {phone}")
        return

    lead = people[0]
    print(f"\nFound: {lead.full_name} (ID: {lead.id})")
    print(f"  Source:   {lead.source}")
    print(f"  Stage:    {lead.stage}")
    print(f"  Street:   {lead.street_name}")
    print(f"  Tags:     {', '.join(lead.tags[:5])}")
    print(f"  Summary:  {(lead.ai_summary or '')[:100]}")

    # SYSTEM_BRAIN classification
    cat_code = lead.category
    cat = system_brain.category(cat_code)
    print(f"\n  Category: {cat_code} — {cat.name}")
    print(f"  Urgency:  {cat.urgency}")
    print(f"  Channel:  {cat.channel_preference}")

    # Decision engine
    engine = DecisionEngine(fub=fub)
    personalization = engine.extract_personalization(lead)
    channel = engine.decide_channel(lead, voice_available=(AGENT_MODE != "text_only"))

    print(f"\n  decide_channel() => {channel}")
    print(f"  Approach:  {personalization['approach']}")
    print(f"  Intro:     {personalization['intro']}")
    print(f"  Key detail: {personalization.get('key_detail', '')}")

    if channel == "skip":
        print("\n  SKIPPED — engine says do not contact.")
        print("  Check logs for reason.")
        return

    # Compose message
    composer = MessageComposer()
    text_msg = engine.evaluate_lead(lead)

    if text_msg and channel in ("text", "both"):
        message = composer.compose_outbound(text_msg.template_id, personalization)
        text_msg.message = message
        print(f"\n  Template: {text_msg.template_id}")
        print(f"  Message:  {message}")

    # Confirm before sending
    print("\n" + "=" * 60)
    actions = []
    if channel in ("text", "both"):
        actions.append("TEXT")
    if channel in ("call", "both"):
        actions.append("CALL")
    print(f"  Ready to: {' + '.join(actions)}")
    print(f"  To: {lead.full_name} @ {phone}")
    auto_send = "--auto" in sys.argv
    if auto_send:
        print("  Auto-send enabled — firing now.")
    else:
        confirm = input("  Send? (y/n): ").strip().lower()
        if confirm != "y":
            print("  Cancelled.")
            return

    # Execute
    if channel in ("text", "both") and text_msg:
        print("\n  Starting browser...")
        browser = BrowserAgent()
        await browser.start()
        if not browser.logged_in:
            print("  Browser login failed")
            return

        phone_obj = lead.best_phone
        success = await browser.send_text(
            person_id=lead.id,
            message=text_msg.message,
            phone_number=phone_obj.number if phone_obj else "",
        )
        if success:
            engine.record_sent(lead.id)
            activity.log("text_sent", lead.id, lead.full_name, text_msg.message,
                         meta={"approach": text_msg.approach, "template": text_msg.template_id})
            print(f"  TEXT SENT")
        else:
            print(f"  TEXT FAILED")

        await browser.save_session()
        await browser.close()

    if channel in ("call", "both"):
        try:
            voice = VoiceAgent()
        except VoiceAgentError as e:
            print(f"  Voice agent not available: {e}")
            return

        print("\n  Placing call...")
        try:
            result = await voice.place_call(lead, personalization, reason="test_run")
            conv_id = result.get("conversation_id")
            engine.record_voice_call(lead.id)
            activity.log("voice_call", lead.id, lead.full_name,
                         f"Test outbound call",
                         meta={"conversation_id": conv_id,
                               "phone": phone_obj.number if phone_obj else ""})
            print(f"  CALL PLACED — conversation_id: {conv_id}")
        except VoiceAgentError as e:
            print(f"  CALL FAILED: {e}")

    print("\n  Done.")


if __name__ == "__main__":
    asyncio.run(main())
