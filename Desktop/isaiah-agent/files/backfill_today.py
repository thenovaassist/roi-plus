"""
One-time backfill script — reconstructs today's contact state from the
daemon log file + activity.jsonl, so when the daemon restarts it doesn't
re-text leads it already touched earlier today.

Run:  python backfill_today.py

Sources, in order of authority:
1. logs/contact_state.json (if it already has today's date, we merge into it)
2. logs/activity.jsonl     (entries logged after activity_logger was added — has lead IDs, authoritative)
3. logs/agent_YYYYMMDD.log (older daemon runs — has names only, resolved to IDs via FUB search)
"""
import json
import logging
import re
import sys
from datetime import datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

LOG_DIR = Path("logs")
ACTIVITY_JSONL = LOG_DIR / "activity.jsonl"
CONTACT_STATE = LOG_DIR / "contact_state.json"

TODAY = datetime.now().strftime("%Y-%m-%d")
DAEMON_LOG = LOG_DIR / f"agent_{TODAY.replace('-', '')}.log"

# Regex for daemon log lines
TEXT_SENT_PAT = re.compile(r"\u2713 \[(\d+)/\d+\] (.+?) \(([^)]+)\)$", re.MULTILINE)
VOICE_CALL_PAT = re.compile(r"\U0001f4de \[(\d+)/\d+\] Voice call to (.+?) \(([^)]+)\)", re.MULTILINE)


def main():
    print(f"Backfill for {TODAY}")
    print("=" * 60)

    texted_today: set[int] = set()
    voice_called_today: set[int] = set()

    # ── Source 1: existing contact_state.json (merge in) ──
    if CONTACT_STATE.exists():
        try:
            existing = json.loads(CONTACT_STATE.read_text(encoding="utf-8"))
            if existing.get("date") == TODAY:
                texted_today.update(int(x) for x in existing.get("texted_today", []))
                voice_called_today.update(int(x) for x in existing.get("voice_called_today", []))
                print(f"  Loaded existing contact_state.json: "
                      f"{len(texted_today)} texted + {len(voice_called_today)} voice-called")
            else:
                print(f"  contact_state.json is from {existing.get('date')}, not merging daily fields")
        except Exception as e:
            print(f"  Could not parse existing contact_state.json: {e}")

    # ── Source 2: activity.jsonl (authoritative — has lead_ids) ──
    print(f"\nReading {ACTIVITY_JSONL}...")
    if not ACTIVITY_JSONL.exists():
        print("  (file does not exist yet)")
    else:
        added_text = 0
        added_voice = 0
        with open(ACTIVITY_JSONL, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue
                ts = entry.get("timestamp", "")
                if not ts.startswith(TODAY):
                    continue
                lead_id = entry.get("lead_id")
                if not lead_id:
                    continue
                etype = entry.get("type")
                if etype == "text_sent":
                    if lead_id not in texted_today:
                        added_text += 1
                    texted_today.add(int(lead_id))
                elif etype == "voice_call":
                    if lead_id not in voice_called_today:
                        added_voice += 1
                    voice_called_today.add(int(lead_id))
        print(f"  → {added_text} new text_sent + {added_voice} new voice_call entries today")

    # ── Source 3: daemon log (older runs — names only) ──
    print(f"\nParsing {DAEMON_LOG}...")
    text_names: set[str] = set()
    voice_names: set[str] = set()
    if not DAEMON_LOG.exists():
        print("  (file does not exist yet)")
    else:
        log_text = DAEMON_LOG.read_text(encoding="utf-8", errors="replace")
        for _, name, _ in TEXT_SENT_PAT.findall(log_text):
            text_names.add(name.strip())
        for _, name, _ in VOICE_CALL_PAT.findall(log_text):
            voice_names.add(name.strip())
        print(f"  → {len(text_names)} unique texted names, {len(voice_names)} unique voice-called names")

    # ── Resolve names to FUB IDs ──
    if text_names or voice_names:
        print(f"\nResolving {len(text_names | voice_names)} names via FUB search...")
        from fub_api import FUBClient
        fub = FUBClient()

        all_names = text_names | voice_names
        resolved: dict[str, list[int]] = {}
        for name in sorted(all_names):
            try:
                results = fub.search_people(name, limit=5)
                ids = [r.id for r in results if _name_matches(r.full_name, name)]
                resolved[name] = ids
                if not ids:
                    print(f"  ⚠️  {name}: no FUB match")
                elif len(ids) > 1:
                    print(f"  ⚠️  {name}: {len(ids)} matches, adding all to skip set ({ids})")
                else:
                    print(f"  ✓  {name} → {ids[0]}")
            except Exception as e:
                print(f"  ✗  {name}: error {e}")
                resolved[name] = []

        for name in text_names:
            for lid in resolved.get(name, []):
                texted_today.add(lid)
        for name in voice_names:
            for lid in resolved.get(name, []):
                voice_called_today.add(lid)

    # ── Write contact_state.json ──
    print()
    print("=" * 60)
    print(f"Writing {CONTACT_STATE}")

    # Preserve existing voice_call_history + cooldown_until if present
    history = {}
    cooldowns = {}
    if CONTACT_STATE.exists():
        try:
            existing = json.loads(CONTACT_STATE.read_text(encoding="utf-8"))
            history = existing.get("voice_call_history", {}) or {}
            cooldowns = existing.get("cooldown_until", {}) or {}
        except Exception:
            pass

    state = {
        "date": TODAY,
        "texted_today": sorted(texted_today),
        "voice_called_today": sorted(voice_called_today),
        "voice_call_history": history,
        "cooldown_until": cooldowns,
    }
    CONTACT_STATE.parent.mkdir(exist_ok=True)
    CONTACT_STATE.write_text(json.dumps(state, indent=2), encoding="utf-8")

    print(f"  texted_today: {len(texted_today)} leads")
    print(f"  voice_called_today: {len(voice_called_today)} leads")
    print(f"  voice_call_history: {len(history)} entries (preserved)")
    print(f"  cooldown_until: {len(cooldowns)} entries (preserved)")
    print()
    print("DONE. Restart the daemon and it will skip these leads today.")


def _name_matches(fub_name: str, search_name: str) -> bool:
    """Loose name match — both must contain the same first+last token."""
    if not fub_name:
        return False
    a = set(fub_name.lower().split())
    b = set(search_name.lower().split())
    # Require at least 2 token overlap, or full equality on a single-token name
    if len(b) == 1:
        return list(b)[0] in a
    return len(a & b) >= 2


if __name__ == "__main__":
    main()
