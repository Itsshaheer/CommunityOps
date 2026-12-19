import json
import sqlite3
from datetime import date, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "pantry.db"
SCHEMA_PATH = BASE_DIR / "schema.sql"
STATUS_PATH = BASE_DIR / "status.json"

SAMPLE_ITEMS = [
    ("Canned Beans", "Dry Goods", 8, 15, "2027-06-01"),
    ("Whole Milk", "Dairy", 3, 10, "2026-12-19"),
    ("Rice (5lb)", "Dry Goods", 22, 10, "2028-01-15"),
    ("Baby Formula", "Essentials", 2, 6, "2027-02-10"),
]

def main():
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        # Seed only an empty database; rerunning the audit never duplicates demo rows.
        if conn.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO items (name, category, qty, min_qty, expires_on) VALUES (?, ?, ?, ?, ?)",
                SAMPLE_ITEMS,
            )
        today = date.today()
        soon = today + timedelta(days=3)
        rows = conn.execute("""
            SELECT id, name, category, qty, min_qty, expires_on,
                   CASE
                     WHEN date(expires_on) <= date(?) THEN 'expiring_soon'
                     WHEN qty < min_qty THEN 'low_stock'
                     ELSE 'ok'
                   END AS status
            FROM items
            ORDER BY
              CASE WHEN date(expires_on) <= date(?) THEN 0
                   WHEN qty < min_qty THEN 1 ELSE 2 END,
              date(expires_on), name COLLATE NOCASE
        """, (soon.isoformat(), soon.isoformat())).fetchall()
        payload = {"updated": today.isoformat(), "items": [dict(row) for row in rows]}
        STATUS_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"Audited {len(rows)} items -> {STATUS_PATH.name} updated.")

if __name__ == "__main__":
    main()
