# Isaiah AI Prospecting Agent
## Full Autopilot Real Estate Lead Engine

**Agent:** Isaiah Aranda — Brian Burds Team, El Paso TX
**CRM:** Follow Up Boss (brianburds.followupboss.com)
**Goal:** Operate like a 5-person team — auto-prospect sellers, buyers, active leads, and inquiries 24/7

---

## Quick Start

### 1. Install Python dependencies
```bash
pip install playwright requests python-dotenv anthropic schedule
playwright install chromium
```

### 2. Configure your `.env` file
```bash
cp .env.example .env
# Edit .env with your actual credentials
```

### 3. Run the agent
```bash
python main.py
```

---

## Architecture

```
┌─────────────────────────────────────────────┐
│           FUB API (Lead Intelligence)        │
│  Pull leads, read profiles, check status     │
└──────────────────┬──────────────────────────┘
                   │
┌──────────────────▼──────────────────────────┐
│          Decision Engine (Your Playbook)      │
│  Skip rules, priority, source-aware intros   │
│  Template selection, personalization          │
└──────────────────┬──────────────────────────┘
                   │
┌──────────────────▼──────────────────────────┐
│        AI Message Composer (Claude API)       │
│  Personalized texts based on lead profile     │
└──────────────────┬──────────────────────────┘
                   │
┌──────────────────▼──────────────────────────┐
│       Browser Automation (Playwright)         │
│  Sends texts via FUB UI, handles replies      │
└──────────────────┬──────────────────────────┘
                   │
┌──────────────────▼──────────────────────────┐
│          Response Handler (AI Agent)          │
│  Reads replies, continues convo, books appts  │
└─────────────────────────────────────────────┘
```

## Phase 2 (Coming Soon)
- ElevenLabs AI voice calling for non-responders
- Calendar integration for appointment booking
- Cloud deployment for true 24/7 operation

---

## File Structure
```
isaiah-agent/
├── .env.example          # Template for credentials
├── main.py               # Entry point — runs the full loop
├── config.py             # Settings and constants
├── fub_api.py            # FUB API client — pull leads, update records
├── decision_engine.py    # Your playbook logic — who/what/when
├── message_composer.py   # Claude API — generate personalized texts
├── browser_agent.py      # Playwright — send texts through FUB UI
├── response_handler.py   # Handle incoming replies
├── models.py             # Data models for leads
└── logs/                 # Activity logs
```
