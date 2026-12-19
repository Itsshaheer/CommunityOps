from datetime import date, timedelta
from pathlib import Path
from contextlib import asynccontextmanager
from typing import Optional
import sqlite3
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .db import connect, init_db, log

@asynccontextmanager
async def lifespan(_app):
    init_db()
    yield

app = FastAPI(title="CommunityOps AI", version="0.1.0", description="Community operations platform with deterministic, no-key automation.", lifespan=lifespan)
STATIC = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")

@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")

class EventIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    event_date: str
    notes: str = ""
class ShiftIn(BaseModel):
    event_id: int
    role: str = Field(min_length=1, max_length=120)
    time: str = Field(min_length=1, max_length=80)
    person: str = Field(default="", max_length=120)
class ItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    category: str = Field(min_length=1, max_length=80)
    qty: int = Field(ge=0)
    min_qty: int = Field(ge=0)
    expires_on: str

@app.get("/api/overview")
def overview():
    today = date.today()
    cutoff = (today + timedelta(days=3)).isoformat()
    with connect() as db:
        items = db.execute("SELECT * FROM items ORDER BY date(expires_on), name COLLATE NOCASE").fetchall()
        shifts = db.execute("SELECT shifts.*, events.name AS event_name, events.event_date FROM shifts JOIN events ON events.id=shifts.event_id ORDER BY date(events.event_date), shifts.id").fetchall()
        events = db.execute("SELECT * FROM events ORDER BY date(event_date), id").fetchall()
    inventory = []
    for row in items:
        item = dict(row)
        item["status"] = "expiring_soon" if item["expires_on"] <= cutoff else ("low_stock" if item["qty"] < item["min_qty"] else "ok")
        inventory.append(item)
    shift_data = [dict(x) for x in shifts]
    return {
        "inventory": inventory,
        "events": [dict(x) for x in events],
        "shifts": shift_data,
        "metrics": {
            "items": len(inventory),
            "inventory_attention": sum(x["status"] != "ok" for x in inventory),
            "shifts": len(shift_data),
            "open_shifts": sum(not x["person"].strip() for x in shift_data),
        },
        "updated": today.isoformat(),
    }

@app.post("/api/events")
def create_event(data: EventIn):
    if not data.name.strip(): raise HTTPException(400, "Event name cannot be blank.")
    try: date.fromisoformat(data.event_date)
    except ValueError: raise HTTPException(400, "Event date must use YYYY-MM-DD.")
    with connect() as db:
        cur = db.execute("INSERT INTO events(name,event_date,notes) VALUES(?,?,?)", (data.name.strip(), data.event_date, data.notes.strip()))
        log(db, "event", cur.lastrowid, "created", data.name)
        return {"id": cur.lastrowid}

@app.post("/api/shifts")
def create_shift(data: ShiftIn):
    if not data.role.strip() or not data.time.strip(): raise HTTPException(400, "Role and time cannot be blank.")
    with connect() as db:
        if not db.execute("SELECT 1 FROM events WHERE id=?", (data.event_id,)).fetchone(): raise HTTPException(404, "Event not found.")
        cur = db.execute("INSERT INTO shifts(event_id,role,time,person) VALUES(?,?,?,?)", (data.event_id, data.role.strip(), data.time.strip(), data.person.strip()))
        log(db, "shift", cur.lastrowid, "created", data.role)
        return {"id": cur.lastrowid}

@app.patch("/api/shifts/{shift_id}")
def update_shift(shift_id: int, data: ShiftIn):
    if not data.role.strip() or not data.time.strip(): raise HTTPException(400, "Role and time cannot be blank.")
    with connect() as db:
        if not db.execute("SELECT 1 FROM events WHERE id=?", (data.event_id,)).fetchone(): raise HTTPException(404, "Event not found.")
        cur = db.execute("UPDATE shifts SET event_id=?,role=?,time=?,person=? WHERE id=?", (data.event_id, data.role.strip(), data.time.strip(), data.person.strip(), shift_id))
        if not cur.rowcount: raise HTTPException(404, "Shift not found.")
        log(db, "shift", shift_id, "updated", data.role)
        return {"ok": True}

@app.delete("/api/shifts/{shift_id}")
def delete_shift(shift_id: int):
    with connect() as db:
        cur = db.execute("DELETE FROM shifts WHERE id=?", (shift_id,))
        if not cur.rowcount: raise HTTPException(404, "Shift not found.")
        log(db, "shift", shift_id, "deleted")
        return {"ok": True}

@app.post("/api/items")
def create_item(data: ItemIn):
    if not data.name.strip() or not data.category.strip(): raise HTTPException(400, "Item name and category cannot be blank.")
    try: date.fromisoformat(data.expires_on)
    except ValueError: raise HTTPException(400, "Expiration date must use YYYY-MM-DD.")
    with connect() as db:
        cur = db.execute("INSERT INTO items(name,category,qty,min_qty,expires_on) VALUES(?,?,?,?,?)", (data.name.strip(), data.category.strip(), data.qty, data.min_qty, data.expires_on))
        log(db, "item", cur.lastrowid, "created", data.name)
        return {"id": cur.lastrowid}

@app.patch("/api/items/{item_id}")
def update_item(item_id: int, data: ItemIn):
    if not data.name.strip() or not data.category.strip(): raise HTTPException(400, "Item name and category cannot be blank.")
    try: date.fromisoformat(data.expires_on)
    except ValueError: raise HTTPException(400, "Expiration date must use YYYY-MM-DD.")
    with connect() as db:
        cur = db.execute("UPDATE items SET name=?,category=?,qty=?,min_qty=?,expires_on=? WHERE id=?", (data.name.strip(), data.category.strip(), data.qty, data.min_qty, data.expires_on, item_id))
        if not cur.rowcount: raise HTTPException(404, "Inventory item not found.")
        log(db, "item", item_id, "updated", data.name)
        return {"ok": True}

@app.delete("/api/items/{item_id}")
def delete_item(item_id: int):
    with connect() as db:
        cur = db.execute("DELETE FROM items WHERE id=?", (item_id,))
        if not cur.rowcount: raise HTTPException(404, "Inventory item not found.")
        log(db, "item", item_id, "deleted")
        return {"ok": True}

@app.get("/api/reports/weekly")
def weekly_report():
    data = overview()
    inv = data["inventory"]
    open_shifts = [s for s in data["shifts"] if not s["person"].strip()]
    low = [i for i in inv if i["status"] == "low_stock"]
    exp = [i for i in inv if i["status"] == "expiring_soon"]
    lines = ["COMMUNITY OPERATIONS REPORT", f"Generated: {data['updated']}", "", f"Volunteer shifts: {len(data['shifts'])}", f"Unfilled shifts: {len(open_shifts)}"]
    lines += [f"- {s['role']} ({s['time']})" for s in open_shifts] or ["- No unfilled shifts"]
    lines += ["", f"Low-stock items: {len(low)}"] + [f"- {i['name']}: {i['qty']} on hand (minimum {i['min_qty']})" for i in low]
    lines += ["", f"Items expiring within 3 days or already expired: {len(exp)}"] + [f"- {i['name']}: {i['expires_on']}" for i in exp]
    lines += ["", "Suggested priorities:"]
    priorities = ([f"Cover {len(open_shifts)} unfilled volunteer shift(s)."] if open_shifts else []) + ([f"Review and restock {len(low)} low-stock item(s)."] if low else []) + ([f"Check {len(exp)} item(s) expiring soon or expired."] if exp else [])
    lines += [f"- {x}" for x in priorities] or ["- No urgent operational issues detected."]
    return {"report": "\n".join(lines), "priorities": priorities}

@app.get("/api/audit-log")
def audit_log():
    with connect() as db:
        return [dict(x) for x in db.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT 100").fetchall()]

@app.get("/health")
def health(): return {"status": "ok"}
