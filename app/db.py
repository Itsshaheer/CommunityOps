from datetime import date
from pathlib import Path
from datetime import date
import sqlite3
import os

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ.get("COMMUNITYOPS_DB", ROOT / "communityops.db"))
LEGACY_SCHEMA = ROOT / "originals" / "inventory" / "schema.sql"


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with connect() as db:
        if LEGACY_SCHEMA.exists():
            db.executescript(LEGACY_SCHEMA.read_text(encoding="utf-8"))
        # Migrate an earlier CommunityOps prototype's flat shift table, if present.
        existing_shift_columns = {row[1] for row in db.execute("PRAGMA table_info(shifts)").fetchall()}
        if existing_shift_columns and "event_id" not in existing_shift_columns:
            db.execute("ALTER TABLE shifts RENAME TO shifts_legacy")
        db.executescript("""
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            event_date TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS shifts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id INTEGER REFERENCES events(id) ON DELETE CASCADE,
            role TEXT NOT NULL,
            time TEXT NOT NULL,
            person TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            entity TEXT NOT NULL,
            entity_id INTEGER,
            action TEXT NOT NULL,
            details TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        """)
        # Preserve any shifts from a prior prototype by grouping them into events.
        legacy_exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='shifts_legacy'").fetchone()
        if legacy_exists:
            legacy_rows = db.execute("SELECT * FROM shifts_legacy").fetchall()
            event_map = {}
            for old in legacy_rows:
                old = dict(old)
                key = (old.get("event_name") or "Imported event", old.get("event_date") or date.today().isoformat())
                if key not in event_map:
                    cur = db.execute("INSERT INTO events(name,event_date,notes) VALUES(?,?,?)", (key[0], key[1], "Migrated from previous CommunityOps prototype"))
                    event_map[key] = cur.lastrowid
                db.execute("INSERT INTO shifts(event_id,role,time,person) VALUES(?,?,?,?)", (event_map[key], old.get("role") or "Volunteer", old.get("shift_time") or "Time TBD", old.get("volunteer") or ""))
            db.execute("DROP TABLE shifts_legacy")
        if db.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 0:
            db.executemany(
                "INSERT INTO items(name,category,qty,min_qty,expires_on) VALUES(?,?,?,?,?)",
                [
                    ("Canned Beans", "Dry Goods", 8, 15, "2027-06-01"),
                    ("Whole Milk", "Dairy", 3, 10, "2026-12-19"),
                    ("Rice (5lb)", "Dry Goods", 22, 10, "2028-01-15"),
                    ("Baby Formula", "Essentials", 2, 6, "2027-02-10"),
                ],
            )
        if db.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0:
            cur = db.execute("INSERT INTO events(name,event_date,notes) VALUES(?,?,?)", ("Community Food Event", date.today().isoformat(), "Demonstration event; edit or delete as needed."))
            db.executemany("INSERT INTO shifts(event_id,role,time,person) VALUES(?,?,?,?)", [
                (cur.lastrowid, "Setup & Chairs", "4:00–5:00 PM", "Amina"),
                (cur.lastrowid, "Food Distribution", "5:00–6:30 PM", ""),
                (cur.lastrowid, "Parking & Welcome", "5:00–6:30 PM", "Bilal"),
                (cur.lastrowid, "Cleanup", "7:00–7:45 PM", ""),
            ])


def log(db, entity, entity_id, action, details=""):
    db.execute("INSERT INTO audit_log(entity,entity_id,action,details) VALUES(?,?,?,?)", (entity, entity_id, action, details))
