#!/usr/bin/env python3
"""CommunityOps AI - local-first community operations starter (no API keys)."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse
import json, sqlite3
from datetime import date, timedelta

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'communityops.db'
HOST, PORT = '127.0.0.1', 8000

def connect():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    return c

def init_db():
    with connect() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS items (
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
          category TEXT NOT NULL, qty INTEGER NOT NULL CHECK(qty>=0),
          min_qty INTEGER NOT NULL CHECK(min_qty>=0), expires_on TEXT NOT NULL,
          created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS shifts (
          id INTEGER PRIMARY KEY AUTOINCREMENT, event_name TEXT NOT NULL,
          event_date TEXT NOT NULL, role TEXT NOT NULL, shift_time TEXT NOT NULL,
          volunteer TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '',
          created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        ''')
        if c.execute('SELECT COUNT(*) FROM items').fetchone()[0] == 0:
            c.executemany('INSERT INTO items(name,category,qty,min_qty,expires_on) VALUES(?,?,?,?,?)', [
              ('Canned Beans','Dry Goods',8,15,'2027-06-01'),
              ('Whole Milk','Dairy',3,10,'2026-12-19'),
              ('Rice (5lb)','Dry Goods',22,10,'2028-01-15'),
              ('Baby Formula','Essentials',2,6,'2027-02-10')])
        if c.execute('SELECT COUNT(*) FROM shifts').fetchone()[0] == 0:
            d = date.today().isoformat()
            c.executemany('INSERT INTO shifts(event_name,event_date,role,shift_time,volunteer) VALUES(?,?,?,?,?)', [
              ('Community Food Distribution',d,'Setup & Chairs','4:00–5:00 PM','Amina'),
              ('Community Food Distribution',d,'Food Distribution','5:00–6:30 PM',''),
              ('Community Food Distribution',d,'Parking & Welcome','5:00–6:30 PM','Bilal'),
              ('Community Food Distribution',d,'Cleanup','7:00–7:45 PM','')])

def item_status(row):
    try: exp = date.fromisoformat(row['expires_on'])
    except ValueError: exp = date.max
    if exp <= date.today() + timedelta(days=3): return 'expiring_soon'
    if row['qty'] < row['min_qty']: return 'low_stock'
    return 'ok'

def dashboard():
    with connect() as c:
        items = [dict(r) for r in c.execute('SELECT * FROM items ORDER BY name COLLATE NOCASE')]
        shifts = [dict(r) for r in c.execute('SELECT * FROM shifts ORDER BY event_date, event_name, shift_time')]
    for x in items: x['status'] = item_status(x)
    open_shifts = [s for s in shifts if not s['volunteer'].strip()]
    flagged = [i for i in items if i['status'] != 'ok']
    priorities = []
    for s in open_shifts: priorities.append(f"Find a volunteer for {s['role']} ({s['event_name']}, {s['event_date']}).")
    for i in flagged:
        if i['status'] == 'expiring_soon': priorities.append(f"Review {i['name']}: expires {i['expires_on']}.")
        else: priorities.append(f"Restock {i['name']}: {i['qty']} on hand; minimum is {i['min_qty']}.")
    return {'updated':date.today().isoformat(),'items':items,'shifts':shifts,
      'metrics':{'items':len(items),'attention_items':len(flagged),'open_shifts':len(open_shifts),'total_shifts':len(shifts)},
      'priorities':priorities}

class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw): super().__init__(*a,directory=str(ROOT/'static'),**kw)
    def log_message(self, fmt, *args): print('%s - %s' % (self.address_string(), fmt%args))
    def send_json(self, data, status=200):
        body=json.dumps(data).encode(); self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Content-Length',str(len(body))); self.send_header('Cache-Control','no-store'); self.end_headers(); self.wfile.write(body)
    def read_json(self):
        n=int(self.headers.get('Content-Length','0'))
        if n>100_000: raise ValueError('Request body too large')
        obj=json.loads(self.rfile.read(n) or b'{}')
        if not isinstance(obj,dict): raise ValueError('Expected a JSON object')
        return obj
    def do_GET(self):
        path=urlparse(self.path).path
        if path=='/api/dashboard': return self.send_json(dashboard())
        if path=='/api/items':
            d=dashboard(); return self.send_json(d['items'])
        if path=='/api/shifts':
            d=dashboard(); return self.send_json(d['shifts'])
        if path.startswith('/api/'): return self.send_json({'error':'Not found'},404)
        if path=='/': self.path='/index.html'
        return super().do_GET()
    def do_POST(self):
        path=urlparse(self.path).path
        try: data=self.read_json()
        except (ValueError,json.JSONDecodeError) as e: return self.send_json({'error':str(e)},400)
        try:
            if path=='/api/items':
                name=str(data.get('name','')).strip(); category=str(data.get('category','')).strip(); exp=str(data.get('expires_on','')).strip()
                qty=data.get('qty'); minimum=data.get('min_qty')
                if not name or not category or not exp: raise ValueError('Name, category and expiration date are required.')
                date.fromisoformat(exp)
                if isinstance(qty,bool) or not isinstance(qty,int) or qty<0 or isinstance(minimum,bool) or not isinstance(minimum,int) or minimum<0: raise ValueError('Quantity and minimum must be non-negative whole numbers.')
                with connect() as c: cur=c.execute('INSERT INTO items(name,category,qty,min_qty,expires_on) VALUES(?,?,?,?,?)',(name,category,qty,minimum,exp)); new_id=cur.lastrowid
                return self.send_json({'id':new_id,'dashboard':dashboard()},201)
            if path=='/api/shifts':
                fields={k:str(data.get(k,'')).strip() for k in ('event_name','event_date','role','shift_time','volunteer','notes')}
                if not all(fields[k] for k in ('event_name','event_date','role','shift_time')): raise ValueError('Event, date, role and time are required.')
                date.fromisoformat(fields['event_date'])
                with connect() as c: cur=c.execute('INSERT INTO shifts(event_name,event_date,role,shift_time,volunteer,notes) VALUES(?,?,?,?,?,?)',tuple(fields.values())); new_id=cur.lastrowid
                return self.send_json({'id':new_id,'dashboard':dashboard()},201)
            return self.send_json({'error':'Not found'},404)
        except (ValueError,sqlite3.IntegrityError) as e: return self.send_json({'error':str(e)},400)
    def do_PATCH(self):
        path=urlparse(self.path).path
        try: data=self.read_json()
        except (ValueError,json.JSONDecodeError) as e: return self.send_json({'error':str(e)},400)
        try:
            parts=path.strip('/').split('/'); table=parts[1]; row_id=int(parts[2])
            if table=='items' and len(parts)==3:
                allowed={'name','category','qty','min_qty','expires_on'}; updates={k:v for k,v in data.items() if k in allowed}
                if not updates: raise ValueError('No editable fields supplied.')
                if 'expires_on' in updates: date.fromisoformat(str(updates['expires_on']))
                for k in ('qty','min_qty'):
                    if k in updates and (isinstance(updates[k],bool) or not isinstance(updates[k],int) or updates[k]<0): raise ValueError(f'{k} must be a non-negative whole number.')
                if any(k in updates and not str(updates[k]).strip() for k in ('name','category')): raise ValueError('Name and category cannot be blank.')
                with connect() as c:
                    cur=c.execute('UPDATE items SET '+','.join(f'{k}=?' for k in updates)+' WHERE id=?',(*updates.values(),row_id))
                    if not cur.rowcount: return self.send_json({'error':'Item not found'},404)
                return self.send_json(dashboard())
            if table=='shifts' and len(parts)==4 and parts[3]=='assign':
                volunteer=str(data.get('volunteer','')).strip()
                with connect() as c:
                    cur=c.execute('UPDATE shifts SET volunteer=? WHERE id=?',(volunteer,row_id))
                    if not cur.rowcount: return self.send_json({'error':'Shift not found'},404)
                return self.send_json(dashboard())
            if table=='shifts' and len(parts)==3:
                allowed={'event_name','event_date','role','shift_time','volunteer','notes'}; updates={k:v for k,v in data.items() if k in allowed}
                if not updates: raise ValueError('No editable fields supplied.')
                if 'event_date' in updates: date.fromisoformat(str(updates['event_date']))
                with connect() as c:
                    cur=c.execute('UPDATE shifts SET '+','.join(f'{k}=?' for k in updates)+' WHERE id=?',(*updates.values(),row_id))
                    if not cur.rowcount: return self.send_json({'error':'Shift not found'},404)
                return self.send_json(dashboard())
            return self.send_json({'error':'Not found'},404)
        except (ValueError,sqlite3.IntegrityError) as e: return self.send_json({'error':str(e)},400)
    def do_DELETE(self):
        parts=urlparse(self.path).path.strip('/').split('/')
        if len(parts)!=3 or parts[0]!='api' or parts[1] not in ('items','shifts'): return self.send_json({'error':'Not found'},404)
        try: row_id=int(parts[2])
        except ValueError: return self.send_json({'error':'Invalid ID'},400)
        with connect() as c:
            cur=c.execute(f'DELETE FROM {parts[1]} WHERE id=?',(row_id,))
            if not cur.rowcount: return self.send_json({'error':'Record not found'},404)
        return self.send_json(dashboard())

if __name__=='__main__':
    init_db()
    print(f'CommunityOps AI running at http://{HOST}:{PORT}')
    ThreadingHTTPServer((HOST,PORT),Handler).serve_forever()
