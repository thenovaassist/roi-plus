"""
Generate a static HTML daily report for Isaiah's activity.

Pulls from three sources and merges them:
 1. logs/activity.jsonl       — authoritative (has lead_ids, templates) but only covers runs after ~10:22am
 2. logs/agent_YYYYMMDD.log   — daemon log, covers the full day (names only, no IDs)
 3. logs/contact_state.json    — authoritative counts

Run:  python daily_report.py [YYYY-MM-DD]
      (defaults to today)

Writes to logs/daily_report_YYYYMMDD.html and opens it.
"""
import json
import html
import re
import sys
import os
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

LOG_DIR = Path("logs")
ACTIVITY_JSONL = LOG_DIR / "activity.jsonl"
CONTACT_STATE = LOG_DIR / "contact_state.json"
FUB_BASE = "https://brianburds.followupboss.com"


def parse_date_arg() -> str:
    if len(sys.argv) > 1:
        return sys.argv[1]
    return datetime.now().strftime("%Y-%m-%d")


def load_activity_jsonl(target_date: str) -> list[dict]:
    if not ACTIVITY_JSONL.exists():
        return []
    entries = []
    with open(ACTIVITY_JSONL, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            if (e.get("timestamp") or "").startswith(target_date):
                entries.append(e)
    return entries


def parse_daemon_log(target_date: str) -> tuple[list[dict], list[dict]]:
    """
    Returns (texts, voices) where each is a list of dicts with time, name,
    approach/reason extracted from the daemon log file.
    """
    log_path = LOG_DIR / f"agent_{target_date.replace('-', '')}.log"
    if not log_path.exists():
        return [], []

    text = log_path.read_text(encoding="utf-8", errors="replace")

    # Match lines with timestamps like:
    # 2026-04-09 08:45:37,342 [INFO] main:   📞 [1/40] Voice call to Daisy Najera (hot_inquiry)
    # 2026-04-09 09:46:32,551 [INFO] main:   ✓ [1/250] Alto Trahan (high_urgency)
    ts_re = r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})"

    voice_pat = re.compile(
        ts_re + r".*?\U0001f4de \[(\d+)/\d+\] Voice call to (.+?) \((.+?)\)",
        re.MULTILINE,
    )
    text_pat = re.compile(
        ts_re + r".*?\u2713 \[(\d+)/\d+\] (.+?) \((.+?)\)$",
        re.MULTILINE,
    )

    voices = [
        {"time": m.group(1), "num": int(m.group(2)), "name": m.group(3).strip(), "reason": m.group(4).strip()}
        for m in voice_pat.finditer(text)
    ]
    texts = [
        {"time": m.group(1), "num": int(m.group(2)), "name": m.group(3).strip(), "approach": m.group(4).strip()}
        for m in text_pat.finditer(text)
    ]
    return texts, voices


def merge_texts(jsonl_entries: list[dict], log_texts: list[dict]) -> list[dict]:
    """
    Merge text events. The JSONL has full bodies + IDs; the log has the full
    day but only names. We prefer JSONL entries when they exist for a name,
    and fall back to log entries otherwise.
    """
    by_name: dict[str, dict] = {}

    # First pass: log entries (whole day, names only)
    for lt in log_texts:
        key = f"{lt['time']}|{lt['name']}"
        by_name[key] = {
            "time": lt["time"],
            "name": lt["name"],
            "approach": lt["approach"],
            "template": None,
            "body": None,
            "lead_id": None,
            "phone": None,
            "source": "log",
        }

    # Second pass: JSONL overrides with richer data when we can match by name+time
    for e in jsonl_entries:
        if e.get("type") != "text_sent":
            continue
        ts = e.get("timestamp", "")
        # Normalize to match log format (strip milliseconds and T)
        try:
            dt = datetime.fromisoformat(ts)
            ts_norm = dt.strftime("%Y-%m-%d %H:%M:%S")
        except (ValueError, TypeError):
            continue
        name = e.get("lead_name", "")
        # Find closest-name match in by_name (they might be off by 1-2 seconds)
        best_key = None
        for key in by_name:
            if name in key:
                best_key = key
                break
        entry = {
            "time": ts_norm,
            "name": name,
            "approach": (e.get("meta") or {}).get("approach"),
            "template": (e.get("meta") or {}).get("template"),
            "body": e.get("body"),
            "lead_id": e.get("lead_id"),
            "phone": (e.get("meta") or {}).get("phone"),
            "source": "jsonl",
        }
        if best_key:
            by_name[best_key] = entry
        else:
            by_name[f"{ts_norm}|{name}"] = entry

    # Sort by time
    return sorted(by_name.values(), key=lambda x: x["time"])


def merge_voices(jsonl_entries: list[dict], log_voices: list[dict]) -> list[dict]:
    by_name: dict[str, dict] = {}

    for lv in log_voices:
        key = f"{lv['time']}|{lv['name']}"
        by_name[key] = {
            "time": lv["time"],
            "name": lv["name"],
            "reason": lv["reason"],
            "conversation_id": None,
            "lead_id": None,
            "phone": None,
            "source": "log",
        }

    for e in jsonl_entries:
        if e.get("type") != "voice_call":
            continue
        ts = e.get("timestamp", "")
        try:
            dt = datetime.fromisoformat(ts)
            ts_norm = dt.strftime("%Y-%m-%d %H:%M:%S")
        except (ValueError, TypeError):
            continue
        name = e.get("lead_name", "")
        best_key = None
        for key in by_name:
            if name in key:
                best_key = key
                break
        entry = {
            "time": ts_norm,
            "name": name,
            "reason": (e.get("meta") or {}).get("reason"),
            "conversation_id": (e.get("meta") or {}).get("conversation_id"),
            "lead_id": e.get("lead_id"),
            "phone": (e.get("meta") or {}).get("phone"),
            "source": "jsonl",
        }
        if best_key:
            by_name[best_key] = entry
        else:
            by_name[f"{ts_norm}|{name}"] = entry

    return sorted(by_name.values(), key=lambda x: x["time"])


# Names we know are agents/vendors that slipped through today
FLAGGED_NAMES = {
    "Michelle Luna Exp Realtor": "eXp agent, FUB user",
    "Robert Carrillo": "Agent (Firepoint Lead Type: Agent)",
    "Audrey Gutierrez": "Agent (tag=Agent, realtor.* email)",
    "Hector Lopez": "Agent (Firepoint Lead Type: Agent)",
    "Jorge Llorens": "Agent (Firepoint Lead Type: Agent)",
    "Irma Saenz                     (Mammoth Rock Title)": "Title company contact",
    "Irma Saenz": "Title company contact (Mammoth Rock Title)",
    "Viviana Ronquillo": "Possible builder/company (Zia Homes)",
    "Jennifer Rivera LST": "Likely listing agent (LST suffix)",
    "Ladymacgmailcom Unknown": "Bad data (email parsed as name)",
}


def is_flagged(name: str) -> str | None:
    for flagged, reason in FLAGGED_NAMES.items():
        if flagged in name or name in flagged:
            return reason
    return None


def build_html(target_date: str, texts: list[dict], voices: list[dict],
               replies: list[dict], transcripts: list[dict],
               state: dict) -> str:
    texted_count = len(state.get("texted_today", []))
    voiced_count = len(state.get("voice_called_today", []))

    # Approach breakdown
    approach_counts = Counter(t.get("approach") or "unknown" for t in texts)
    template_counts = Counter(t.get("template") for t in texts if t.get("template"))
    reason_counts = Counter(v.get("reason") or "unknown" for v in voices)

    # Flagged contacts
    flagged_texts = [(t, is_flagged(t["name"])) for t in texts if is_flagged(t["name"])]
    flagged_voices = [(v, is_flagged(v["name"])) for v in voices if is_flagged(v["name"])]

    # Format helpers
    def esc(s):
        return html.escape(str(s)) if s else ""

    def fub_link(lead_id, label):
        if lead_id:
            return f'<a href="{FUB_BASE}/2/people/view/{lead_id}" target="_blank">{esc(label)}</a>'
        return esc(label)

    def time_only(ts):
        try:
            return datetime.strptime(ts, "%Y-%m-%d %H:%M:%S").strftime("%I:%M:%S %p")
        except Exception:
            return ts

    # Stat cards
    stat_cards = []
    stat_cards.append(('Unique Texted', texted_count, '#22c55e'))
    stat_cards.append(('Voice Calls Placed', voiced_count, '#3b82f6'))
    stat_cards.append(('Voice Transcripts', len(transcripts), '#8b5cf6'))
    stat_cards.append(('Replies Received', len(replies), '#f59e0b'))
    stat_cards.append(('Flagged Contacts', len(flagged_texts) + len(flagged_voices), '#ef4444'))

    stat_html = "\n".join(
        f'<div class="stat" style="border-left-color: {c}">'
        f'<div class="stat-num" style="color: {c}">{n}</div>'
        f'<div class="stat-label">{lbl}</div></div>'
        for lbl, n, c in stat_cards
    )

    # Approach table
    approach_rows = "\n".join(
        f'<tr><td>{esc(a)}</td><td style="text-align:right">{n}</td>'
        f'<td><div class="bar" style="width:{int(n*100/max(approach_counts.values()))}%"></div></td></tr>'
        for a, n in approach_counts.most_common()
    )

    # Template table
    template_rows = "\n".join(
        f'<tr><td>{esc(t)}</td><td style="text-align:right">{n}</td>'
        f'<td><div class="bar" style="width:{int(n*100/max(template_counts.values()) if template_counts else 1)}%; background:#8b5cf6"></div></td></tr>'
        for t, n in template_counts.most_common()
    )

    # Voice table
    voice_rows = "\n".join(
        f'<tr>'
        f'<td class="time">{esc(time_only(v["time"]))}</td>'
        f'<td>{fub_link(v.get("lead_id"), v["name"])}</td>'
        f'<td><span class="pill" style="background:#3b82f6">{esc(v.get("reason"))}</span></td>'
        f'<td class="mono">{esc(v.get("phone") or "")}</td>'
        + (f'<td class="flag">⚠️ {esc(is_flagged(v["name"]))}</td>' if is_flagged(v["name"]) else '<td></td>')
        + f'</tr>'
        for v in voices
    )

    # Text table
    text_rows = []
    for t in texts:
        flag_cell = (
            f'<td class="flag">⚠️ {esc(is_flagged(t["name"]))}</td>'
            if is_flagged(t["name"]) else '<td></td>'
        )
        body_cell = (
            f'<td class="body">{esc(t["body"])}</td>'
            if t.get("body") else '<td class="body empty">(body not logged — pre-HTML-logger run)</td>'
        )
        text_rows.append(
            f'<tr class="{"flagged" if is_flagged(t["name"]) else ""}">'
            f'<td class="time">{esc(time_only(t["time"]))}</td>'
            f'<td>{fub_link(t.get("lead_id"), t["name"])}</td>'
            f'<td><span class="pill" style="background:#22c55e">{esc(t.get("approach"))}</span></td>'
            f'<td class="mono tiny">{esc(t.get("template") or "")}</td>'
            f'{body_cell}'
            f'{flag_cell}'
            f'</tr>'
        )
    text_rows_html = "\n".join(text_rows)

    # Flagged section
    flagged_html = ""
    all_flagged = flagged_texts + flagged_voices
    if all_flagged:
        rows = "\n".join(
            f'<tr><td>{esc(item["name"])}</td><td>{esc(reason)}</td>'
            f'<td class="time">{esc(time_only(item["time"]))}</td></tr>'
            for item, reason in all_flagged
        )
        flagged_html = f"""
  <section>
    <h2>⚠️ Flagged Contacts (agents/vendors/bad data that slipped through)</h2>
    <p class="muted">These should not have been contacted. The new comprehensive skip rules (pending tomorrow) will catch these going forward. All known agents are now on permanent cooldown.</p>
    <table class="flagged-table">
      <thead><tr><th>Name</th><th>Reason</th><th>Time</th></tr></thead>
      <tbody>{rows}</tbody>
    </table>
  </section>"""

    display_date = datetime.strptime(target_date, "%Y-%m-%d").strftime("%A, %B %d, %Y")

    html_out = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Isaiah Daily Report — {target_date}</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    background: #0f172a; color: #e2e8f0;
    max-width: 1200px; margin: 0 auto; padding: 24px 32px 80px;
  }}
  h1 {{ color: #60a5fa; margin: 0 0 4px; font-size: 32px; }}
  h2 {{ color: #60a5fa; margin: 40px 0 12px; font-size: 20px; border-bottom: 1px solid #334155; padding-bottom: 6px; }}
  .subtitle {{ color: #94a3b8; font-size: 14px; margin-bottom: 24px; }}
  .muted {{ color: #94a3b8; font-size: 13px; }}
  .stats {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
    gap: 12px; margin: 24px 0;
  }}
  .stat {{
    background: #1e293b; padding: 16px 18px; border-radius: 8px;
    border-left: 4px solid #475569;
  }}
  .stat-num {{ font-size: 32px; font-weight: 700; line-height: 1; }}
  .stat-label {{
    font-size: 11px; color: #94a3b8; text-transform: uppercase;
    margin-top: 6px; letter-spacing: 0.5px;
  }}
  table {{
    width: 100%; border-collapse: collapse; margin-top: 12px;
    background: #1e293b; border-radius: 8px; overflow: hidden;
  }}
  th, td {{
    padding: 10px 14px; text-align: left; font-size: 13px;
    border-bottom: 1px solid #334155; vertical-align: top;
  }}
  th {{ background: #0f172a; color: #94a3b8; text-transform: uppercase; font-size: 11px; letter-spacing: 0.5px; }}
  tr:last-child td {{ border-bottom: none; }}
  tr.flagged {{ background: rgba(239, 68, 68, 0.08); }}
  tr:hover {{ background: #273449; }}
  td a {{ color: #60a5fa; text-decoration: none; font-weight: 500; }}
  td a:hover {{ text-decoration: underline; }}
  .time {{ color: #94a3b8; white-space: nowrap; font-size: 12px; font-family: ui-monospace, monospace; }}
  .mono {{ font-family: ui-monospace, monospace; font-size: 12px; color: #cbd5e1; }}
  .tiny {{ font-size: 11px; color: #64748b; }}
  .body {{ color: #cbd5e1; font-size: 13px; max-width: 480px; }}
  .body.empty {{ color: #475569; font-style: italic; }}
  .flag {{ color: #fbbf24; font-size: 12px; white-space: nowrap; }}
  .pill {{
    display: inline-block; padding: 2px 10px; border-radius: 12px;
    font-size: 10px; font-weight: 600; text-transform: uppercase;
    letter-spacing: 0.5px; color: white; white-space: nowrap;
  }}
  .bar {{ height: 6px; background: #22c55e; border-radius: 3px; }}
  section {{ margin-top: 32px; }}
  .footer {{ margin-top: 60px; color: #64748b; font-size: 12px; text-align: center; }}
</style>
</head>
<body>

<h1>🤖 Isaiah Daily Report</h1>
<div class="subtitle">{display_date} · Generated {datetime.now().strftime('%I:%M:%S %p')}</div>

<div class="stats">
{stat_html}
</div>

<section>
  <h2>📞 Voice Calls ({len(voices)})</h2>
  <p class="muted">All outbound calls placed today. Names in <span style="color:#60a5fa">blue</span> link to the contact in FUB.</p>
  <table>
    <thead><tr><th>Time</th><th>Lead</th><th>Reason</th><th>Phone</th><th>Flag</th></tr></thead>
    <tbody>{voice_rows}</tbody>
  </table>
</section>

<section>
  <h2>💬 Texts Sent ({len(texts)})</h2>
  <p class="muted">Sent via the FUB browser automation. Full message body shown when available (the morning runs predated the HTML logger so bodies aren't captured for those).</p>
  <table>
    <thead><tr><th>Time</th><th>Lead</th><th>Approach</th><th>Template</th><th>Body</th><th>Flag</th></tr></thead>
    <tbody>{text_rows_html}</tbody>
  </table>
</section>
{flagged_html}

<section>
  <h2>🎯 Approach Breakdown</h2>
  <table>
    <thead><tr><th>Approach</th><th style="text-align:right">Count</th><th>Distribution</th></tr></thead>
    <tbody>{approach_rows}</tbody>
  </table>
</section>

<section>
  <h2>📝 Templates Used (logged only)</h2>
  <p class="muted">Only counts templates captured by the activity logger (active after ~10:22am). Earlier runs used the same template rotation.</p>
  <table>
    <thead><tr><th>Template</th><th style="text-align:right">Count</th><th>Distribution</th></tr></thead>
    <tbody>{template_rows}</tbody>
  </table>
</section>

<div class="footer">
  Generated by daily_report.py · {datetime.now().isoformat()}<br>
  Source files: logs/activity.jsonl · logs/agent_{target_date.replace('-','')}.log · logs/contact_state.json
</div>

</body>
</html>
"""
    return html_out


def main():
    target_date = parse_date_arg()
    print(f"Generating report for {target_date}...")

    jsonl_entries = load_activity_jsonl(target_date)
    log_texts, log_voices = parse_daemon_log(target_date)

    replies = [e for e in jsonl_entries if e.get("type") == "reply_received"]
    transcripts = [e for e in jsonl_entries if e.get("type") == "voice_transcript"]

    texts = merge_texts(jsonl_entries, log_texts)
    voices = merge_voices(jsonl_entries, log_voices)

    state = {}
    if CONTACT_STATE.exists():
        state = json.loads(CONTACT_STATE.read_text(encoding="utf-8"))

    html_out = build_html(target_date, texts, voices, replies, transcripts, state)

    out_path = LOG_DIR / f"daily_report_{target_date.replace('-', '')}.html"
    out_path.write_text(html_out, encoding="utf-8")
    print(f"  → {len(texts)} texts, {len(voices)} voice calls")
    print(f"  → wrote {out_path.absolute()}")

    # Open in default browser (Windows)
    if sys.platform.startswith("win"):
        os.startfile(str(out_path.absolute()))
    elif sys.platform == "darwin":
        os.system(f"open '{out_path.absolute()}'")
    else:
        os.system(f"xdg-open '{out_path.absolute()}'")


if __name__ == "__main__":
    main()
