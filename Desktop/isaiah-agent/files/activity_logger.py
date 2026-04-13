"""
Activity Logger — writes Isaiah's actions to a self-contained HTML page
instead of polluting the FUB notes tab.

Persistence: every entry is appended to logs/activity.jsonl (one JSON per
line). The HTML page is fully regenerated from the JSONL on every write,
which keeps it bulletproof — if the HTML ever gets corrupted, the next
log call rebuilds it from the source of truth.

Open logs/activity.html in a browser. It auto-refreshes every 30 seconds
so you can leave it open and watch the daemon work in real time.
"""
import json
import html
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

LOG_DIR = Path("logs")
JSONL_PATH = LOG_DIR / "activity.jsonl"
HTML_PATH = LOG_DIR / "activity.html"
FUB_BASE = "https://brianburds.followupboss.com"
MAX_RENDERED_ENTRIES = 500  # cap HTML render for browser performance

# Activity type → (display label, color)
TYPES = {
    "text_sent":          ("Text Sent",        "#22c55e"),
    "voice_call":         ("Voice Call",       "#3b82f6"),
    "voice_transcript":   ("Call Transcript",  "#8b5cf6"),
    "reply_received":     ("Reply",            "#f59e0b"),
    "intent_classified":  ("Intent",           "#06b6d4"),
    "appointment_set":    ("Appointment",      "#ef4444"),
    "stage_updated":      ("Stage Updated",    "#14b8a6"),
    "dnc":                ("DNC Request",      "#6b7280"),
    "info_request":       ("Info Request",     "#a855f7"),
    "followup_scheduled": ("Follow-Up",        "#eab308"),
    "skip":               ("Skipped",          "#9ca3af"),
    "error":              ("Error",            "#dc2626"),
    "reply_handled":      ("Reply Handled",    "#10b981"),
    "reply_escalated":    ("Escalated",        "#f97316"),
    "escalated_to_isaiah":("@Isaiah",          "#ef4444"),
}

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="refresh" content="30">
<title>Isaiah Activity Log</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif;
    background: #0f172a; color: #e2e8f0; max-width: 1000px;
    margin: 0 auto; padding: 24px;
  }}
  h1 {{ color: #60a5fa; margin: 0 0 4px 0; font-size: 28px; }}
  .subtitle {{ color: #94a3b8; font-size: 13px; margin-bottom: 24px; }}
  .stats {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
    gap: 12px; margin-bottom: 24px;
  }}
  .stat {{
    background: #1e293b; padding: 14px 16px; border-radius: 8px;
    border-left: 4px solid #475569;
  }}
  .stat-num {{ font-size: 26px; font-weight: 700; line-height: 1; }}
  .stat-label {{
    font-size: 11px; color: #94a3b8; text-transform: uppercase;
    margin-top: 4px; letter-spacing: 0.5px;
  }}
  .filter-bar {{
    display: flex; gap: 8px; margin-bottom: 16px; flex-wrap: wrap;
  }}
  .filter-btn {{
    background: #1e293b; color: #cbd5e1; border: 1px solid #334155;
    padding: 6px 12px; border-radius: 6px; font-size: 12px;
    cursor: pointer; text-transform: uppercase; letter-spacing: 0.5px;
  }}
  .filter-btn:hover {{ background: #334155; }}
  .filter-btn.active {{ background: #3b82f6; border-color: #3b82f6; color: white; }}
  .entry {{
    background: #1e293b; border-left: 4px solid #475569;
    padding: 16px; margin-bottom: 12px; border-radius: 6px;
    transition: opacity 0.2s;
  }}
  .entry.hidden {{ display: none; }}
  .entry-header {{
    display: flex; justify-content: space-between;
    align-items: baseline; margin-bottom: 10px; gap: 12px;
  }}
  .entry-type {{
    display: inline-block; padding: 3px 10px; border-radius: 12px;
    font-size: 10px; font-weight: 700; text-transform: uppercase;
    letter-spacing: 0.5px; color: white; white-space: nowrap;
  }}
  .entry-time {{ color: #94a3b8; font-size: 12px; white-space: nowrap; }}
  .entry-lead {{ font-weight: 600; color: #f1f5f9; margin-bottom: 6px; font-size: 15px; }}
  .entry-lead a {{ color: #60a5fa; text-decoration: none; }}
  .entry-lead a:hover {{ text-decoration: underline; }}
  .entry-lead .lead-id {{ color: #64748b; font-weight: 400; font-size: 12px; margin-left: 6px; }}
  .entry-body {{
    color: #cbd5e1; font-size: 14px; line-height: 1.55;
    white-space: pre-wrap; word-wrap: break-word;
  }}
  .entry-meta {{
    color: #64748b; font-size: 11px; margin-top: 10px;
    padding-top: 8px; border-top: 1px solid #334155;
  }}
  .empty {{ text-align: center; color: #64748b; padding: 60px 20px; }}
</style>
</head>
<body>
<h1>🤖 Isaiah Activity Log</h1>
<div class="subtitle">Auto-refreshing every 30s · {total} total entries · Last updated {now}</div>
<div class="stats">
{stat_cards}
</div>
<div class="filter-bar">
  <button class="filter-btn active" onclick="filter('all', this)">All</button>
{filter_buttons}
</div>
{entries}
<script>
function filter(type, btn) {{
  document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  document.querySelectorAll('.entry').forEach(e => {{
    if (type === 'all' || e.dataset.type === type) e.classList.remove('hidden');
    else e.classList.add('hidden');
  }});
}}
</script>
</body>
</html>"""


def log(activity_type: str, lead_id: int, lead_name: str,
        body: str, meta: Optional[dict] = None):
    """
    Append an activity entry and regenerate the HTML page.

    activity_type: one of TYPES keys (e.g. "text_sent", "voice_call")
    lead_id: FUB person ID (used to build a clickable link)
    lead_name: display name
    body: the message body, transcript, or description
    meta: optional dict of extra fields (template_id, intent, conversation_id, etc.)
    """
    try:
        LOG_DIR.mkdir(exist_ok=True)
        entry = {
            "timestamp": datetime.now().isoformat(),
            "type": activity_type,
            "lead_id": lead_id,
            "lead_name": lead_name,
            "body": body,
            "meta": meta or {},
        }
        with open(JSONL_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
        _regenerate_html()
    except Exception as e:
        logger.error(f"activity_logger.log failed: {e}")


def _regenerate_html():
    """Read all entries from JSONL and rebuild the HTML page."""
    if not JSONL_PATH.exists():
        return

    entries = []
    with open(JSONL_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    entries.append(json.loads(line))
                except json.JSONDecodeError:
                    pass

    # Newest first
    entries.sort(key=lambda x: x.get("timestamp", ""), reverse=True)

    # Stat counts by type
    counts = {}
    for e in entries:
        t = e.get("type", "unknown")
        counts[t] = counts.get(t, 0) + 1

    # Render stat cards (only for types that have entries)
    stat_cards = []
    for type_key, (label, color) in TYPES.items():
        count = counts.get(type_key, 0)
        if count > 0:
            stat_cards.append(
                f'<div class="stat" style="border-left-color: {color}">'
                f'<div class="stat-num" style="color: {color}">{count}</div>'
                f'<div class="stat-label">{label}</div></div>'
            )

    # Filter buttons (only for types with entries)
    filter_buttons = []
    for type_key, (label, color) in TYPES.items():
        if counts.get(type_key, 0) > 0:
            filter_buttons.append(
                f'<button class="filter-btn" onclick="filter({type_key!r}, this)">{label}</button>'
            )

    # Render entries (cap for performance)
    entry_html = []
    for e in entries[:MAX_RENDERED_ENTRIES]:
        type_key = e.get("type", "unknown")
        label, color = TYPES.get(type_key, (type_key, "#94a3b8"))
        ts = e.get("timestamp", "")
        try:
            dt = datetime.fromisoformat(ts)
            time_str = dt.strftime("%b %d · %I:%M:%S %p")
        except (ValueError, TypeError):
            time_str = ts

        lead_id = e.get("lead_id", 0)
        lead_name = html.escape(e.get("lead_name", "Unknown"))
        body = html.escape(e.get("body", ""))
        meta = e.get("meta", {}) or {}
        meta_parts = [f"{k}: {v}" for k, v in meta.items() if v]
        meta_str = " · ".join(meta_parts)

        entry_html.append(
            f'<div class="entry" data-type="{type_key}" style="border-left-color: {color}">\n'
            f'  <div class="entry-header">\n'
            f'    <span class="entry-type" style="background: {color}">{label}</span>\n'
            f'    <span class="entry-time">{time_str}</span>\n'
            f'  </div>\n'
            f'  <div class="entry-lead">'
            f'<a href="{FUB_BASE}/2/people/view/{lead_id}" target="_blank">{lead_name}</a>'
            f'<span class="lead-id">#{lead_id}</span>'
            f'</div>\n'
            f'  <div class="entry-body">{body}</div>\n'
            + (f'  <div class="entry-meta">{html.escape(meta_str)}</div>\n' if meta_str else "")
            + f'</div>'
        )

    if not entry_html:
        entry_html = ['<div class="empty">No activity yet. Start the daemon and refresh.</div>']

    html_out = HTML_TEMPLATE.format(
        total=len(entries),
        now=datetime.now().strftime("%I:%M:%S %p"),
        stat_cards="\n".join(stat_cards) or '<div class="stat"><div class="stat-num">0</div><div class="stat-label">No activity</div></div>',
        filter_buttons="\n  ".join(filter_buttons),
        entries="\n".join(entry_html),
    )

    HTML_PATH.write_text(html_out, encoding="utf-8")
