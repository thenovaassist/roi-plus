"""
Read-only diagnostic — pulls leads from the priority lists and reports
exactly which ones the new comprehensive `_should_skip_for_role` rules
would block, broken down by reason. Lets us preview the new rules before
going live so we don't accidentally lock out real leads.

Run:  python scan_skip_preview.py

This script makes ZERO outbound contacts. It only reads from FUB.
"""
import sys
from collections import Counter, defaultdict

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from fub_api import FUBClient
from decision_engine import DecisionEngine
from config import PRIORITY_LISTS


def main():
    print("=" * 70)
    print("  SKIP RULE PREVIEW — read-only, no contacts will be touched")
    print("=" * 70)
    print()

    fub = FUBClient()
    engine = DecisionEngine(fub=fub)

    print(f"Loaded team exclusion list: {len(engine._team_emails)} emails, "
          f"{len(engine._team_names)} names")
    print(f"Loaded persistent state: {len(engine.contacted_today)} texted today, "
          f"{len(engine.voice_called_ids)} voice-called today, "
          f"{len(engine.cooldown_until)} on cooldown")
    print()

    # Pull leads from each priority list
    all_leads = []
    list_seen_ids = set()
    for plist in PRIORITY_LISTS:
        name = plist["name"]
        try:
            if "smart_list_id" in plist:
                leads = fub.get_people_by_smart_list(plist["smart_list_id"], limit=100)
            elif "filter" in plist:
                leads = fub.get_people(limit=100, **plist["filter"])
            else:
                continue
        except Exception as e:
            print(f"  ! {name}: error fetching: {e}")
            continue
        new = [lead for lead in leads if lead.id not in list_seen_ids]
        for lead in new:
            list_seen_ids.add(lead.id)
        all_leads.extend(new)
        print(f"  • {name:30s} {len(leads):4d} fetched ({len(new)} new unique)")

    print()
    print(f"Total unique leads in priority lists: {len(all_leads)}")
    print()

    # Now run each lead through _should_skip_for_role
    skip_reasons: Counter = Counter()
    skip_examples: dict[str, list] = defaultdict(list)
    pass_count = 0
    pass_with_phone = 0

    for lead in all_leads:
        skip, reason = engine._should_skip_for_role(lead)
        if skip:
            skip_reasons[reason] += 1
            if len(skip_examples[reason]) < 5:
                skip_examples[reason].append(lead)
        else:
            pass_count += 1
            if lead.best_phone:
                pass_with_phone += 1

    # Report
    print("=" * 70)
    print("  RESULTS")
    print("=" * 70)
    print()
    print(f"  ✓ PASS  (would be contacted):           {pass_count:4d}")
    print(f"  ✓ PASS with valid phone:                {pass_with_phone:4d}")
    print(f"  ✗ SKIP  (caught by new role rules):     {sum(skip_reasons.values()):4d}")
    print()

    print("BREAKDOWN BY REASON:")
    print("-" * 70)
    for reason, count in skip_reasons.most_common():
        print(f"  {count:4d}  {reason}")
    print()

    print("SAMPLES (first 5 per reason category):")
    print("-" * 70)
    for reason, count in skip_reasons.most_common():
        print()
        print(f"  [{reason}] ({count} total)")
        for lead in skip_examples[reason]:
            email = (lead.emails[0] if lead.emails else "")[:40]
            tags = ", ".join(lead.tags[:3])[:60]
            print(f"    [{lead.id}] {lead.full_name[:30]:30s}  src={lead.source!r:25s}")
            if email:
                print(f"           email={email}")
            if tags:
                print(f"           tags=[{tags}]")
    print()
    print("=" * 70)
    print("Sanity-check the samples above. If anything looks like a real lead")
    print("being wrongly flagged, narrow the rule in decision_engine.py.")
    print("=" * 70)


if __name__ == "__main__":
    main()
