CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    qty INTEGER NOT NULL CHECK (qty >= 0),
    min_qty INTEGER NOT NULL CHECK (min_qty >= 0),
    expires_on TEXT NOT NULL
);
