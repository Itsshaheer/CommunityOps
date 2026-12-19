# CommunityOps

A local-first community operations app combining the user's volunteer shift planner and pantry inventory tracker. The first version deliberately uses deterministic Python/SQL rules instead of an external AI API, so no Claude key is required.

## Included in this first build

- Volunteer events and shifts stored in SQLite (not browser localStorage).
- Add and remove shifts; track covered/unfilled roles.
- Pantry inventory stored in SQLite, with add/edit/delete operations.
- Low-stock and three-day expiration flags.
- Weekly operations report generated from real database records.
- Audit log for item, shift, and event changes.
- Safe text rendering in the browser and server-side input validation.
- Original Inventory System files preserved under `originals/inventory/`.

## Run locally

Python 3.10+ recommended.

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000. API documentation is at http://127.0.0.1:8000/docs.

The database is created as `communityops.db` in the project root. The app seeds demo rows only when the relevant tables are empty. You can edit or delete demo records in the UI.

## Docker

```bash
docker compose up --build
```
The Docker Compose configuration mounts `./data` to `/app/data` and sets `COMMUNITYOPS_DB=/app/data/communityops.db`. This keeps the SQLite database persistent across container restarts and recreation. This is a prototype configuration, not a production deployment.
## Important limitations before real-world use

- No authentication or multi-organization tenant isolation yet.
- No automatic emails or Google Forms ingestion in this integrated version; the original Apps Script example is preserved.
- No live AI model; reports and recommendations are deterministic rules, not generative AI.
- No automated cloud deployment or production backup configuration.
- The sample event date is demo data and should be edited or deleted.

## Project layout

- `app/main.py` — FastAPI routes and operational rules.
- `app/db.py` — SQLite initialization and audit logging.
- `app/static/index.html` — unified web dashboard.
- `originals/inventory/` — unmodified uploaded inventory project files.
- `originals/volunteer/` — reserved for the original volunteer source snapshot.
