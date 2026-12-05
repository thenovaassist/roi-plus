---
name: roi-add-crm
description: "Add support for a new CRM (BoldTrail, Lofty, or another) to ROI so the same agents work on it. Use when a team on a CRM other than Follow Up Boss is onboarding, or when extending a partly supported CRM."
---

# Adding a CRM

Agents never learn a CRM. Census researches it and writes routes; agents follow the routes. So a new CRM is three
pieces, in this order:

1. **Research file** `config/crm/<crm>.yaml` (copy `fub.yaml`). From the CRM's official API docs only, with the date:
   rate limits, each capability (`api: true|false`, a read-only `probe`, `write: true` for writes), and every trap
   (what the API can't do, what could contact a client on its own). Fill the template in
   `docs/system/04-crm-sending.md` too. Check the CRM's terms on automation. No scraping, no browser automation.
2. **Adapter** `workforce/src/roi/crm/<crm>.py` implementing `crm/base.py` (normalized Person/Call/Text shapes,
   `PROBES`, 429 handling). No CRM field names outside this file. Register it in `crm/__init__.py`.
3. **Send route** in `workforce/src/roi/send_router.py` only if the CRM has a documented way to send
   (native API, or an automation the team confirms). Otherwise the team uses `twilio_branded`.

## Done means
- `roi census research` shows a route for every job, with honest gaps.
- Tests like `tests/test_crm_research.py` pass for the new adapter on SQLite and Postgres.
- Guardian still decides every write; nothing in the adapter calls the CRM outside Courier or a read.
