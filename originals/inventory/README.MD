# Pantry Stock & Alert Board

A lightweight inventory and expiration dashboard for community food pantries.

## Stack
- SQLite stores inventory in `pantry.db`.
- Python (`audit.py`) reads the database and writes `status.json`.
- `index.html` is a static dashboard that loads `status.json`.
- `apps-script.gs` is an optional Google Apps Script email notification example.

## Run locally
Requires Python 3.8+; no third-party Python packages are needed.

```bash
python audit.py
python -m http.server 8000
```

Open http://localhost:8000. Do not open `index.html` directly as a `file://` URL; browsers block local `fetch()` requests in that mode.

The first run creates `pantry.db` and seeds four demonstration items. Later runs preserve the database and do not add duplicate sample rows.

## Deploy to Vercel (static dashboard)
Vercel does **not** run `audit.py` automatically.

1. Run `python audit.py` locally after changing inventory.
2. Commit both `index.html` and the generated `status.json`.
3. Push to GitHub; Vercel redeploys the static files.
4. The deployed dashboard reads the committed `status.json`.

The browser dashboard is read-only. Editing stock levels requires updating SQLite and regenerating `status.json`, or adding a real API/backend.

## Files
- `index.html` — responsive dashboard, safe text rendering, loading/error states.
- `audit.py` — idempotent database initialization and status export.
- `schema.sql` — table definition only; sample rows are seeded once by Python.
- `status.json` — generated dashboard data; commit this file for static hosting.
- `apps-script.gs` — optional email notification example. Set `COORDINATOR_EMAIL` in Apps Script project properties and configure a form-submit trigger before use.
