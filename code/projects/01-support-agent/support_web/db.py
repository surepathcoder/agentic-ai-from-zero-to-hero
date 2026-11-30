"""Database helpers and the tables the web app adds to the book's schema.

The book's tables (orders, tickets) keep every column the book's tools
use. We only ADD columns and tables, so support_tools.py runs unchanged.
"""

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

# Bump when the tables change. An older demo database is rebuilt.
SCHEMA_VERSION = 2

EXTRA_SCHEMA = """
CREATE TABLE customers (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    joined_on TEXT NOT NULL,
    address TEXT NOT NULL,
    tier TEXT NOT NULL DEFAULT 'Member'     -- Member | Plus
);
CREATE TABLE staff (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);
CREATE TABLE products (
    item TEXT PRIMARY KEY,
    item_type TEXT NOT NULL,
    price REAL NOT NULL,
    stock INTEGER NOT NULL,
    rating REAL NOT NULL,
    summary TEXT NOT NULL,
    specs TEXT NOT NULL,
    works_with TEXT NOT NULL DEFAULT ''
);
ALTER TABLE orders ADD COLUMN placed_at TEXT;
ALTER TABLE orders ADD COLUMN total REAL;
ALTER TABLE orders ADD COLUMN tracking_number TEXT;
ALTER TABLE orders ADD COLUMN shipping_address TEXT;
ALTER TABLE orders ADD COLUMN shipping_cost REAL NOT NULL DEFAULT 0;
ALTER TABLE orders ADD COLUMN last_scan_at TEXT;
ALTER TABLE tickets ADD COLUMN kind TEXT NOT NULL DEFAULT 'general';
ALTER TABLE tickets ADD COLUMN conversation_id TEXT;
ALTER TABLE tickets ADD COLUMN status TEXT NOT NULL DEFAULT 'open';
ALTER TABLE tickets ADD COLUMN resolution TEXT;
ALTER TABLE tickets ADD COLUMN resolved_by TEXT;
ALTER TABLE tickets ADD COLUMN resolved_at TEXT;
CREATE TABLE returns (
    ra_number TEXT PRIMARY KEY,
    order_id TEXT NOT NULL UNIQUE,
    customer_id TEXT NOT NULL,
    faulty INTEGER NOT NULL,
    fee REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'awaiting_package',
    created_at TEXT NOT NULL
);
CREATE TABLE credits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id TEXT NOT NULL,
    order_id TEXT,
    amount REAL NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE (order_id, reason)
);
CREATE TABLE callbacks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id TEXT NOT NULL,
    slot TEXT NOT NULL,              -- ISO time, US Eastern
    topic TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'booked',
    created_at TEXT NOT NULL
);
CREATE TABLE outbox (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id TEXT NOT NULL,
    to_email TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id TEXT NOT NULL,
    note TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE sessions (
    token_hash TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    role TEXT NOT NULL,             -- customer | staff
    expires_at TEXT NOT NULL
);
CREATE TABLE conversations (
    id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    pending TEXT                    -- actions waiting for approval (JSON)
);
CREATE TABLE messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL REFERENCES conversations (id),
    role TEXT NOT NULL,             -- user | assistant
    content TEXT NOT NULL,
    citations TEXT NOT NULL DEFAULT '[]',
    cards TEXT NOT NULL DEFAULT '[]',
    suggestions TEXT NOT NULL DEFAULT '[]',
    tools TEXT NOT NULL DEFAULT '[]',
    verified INTEGER,               -- NULL when there are no citations
    escalated INTEGER NOT NULL DEFAULT 0,
    latency_ms INTEGER,
    feedback INTEGER,               -- 1 = helpful, -1 = not helpful
    created_at TEXT NOT NULL
);
CREATE INDEX orders_by_customer ON orders (customer_id);
CREATE INDEX conversations_by_customer ON conversations (customer_id);
CREATE INDEX messages_by_conversation ON messages (conversation_id);
"""


def schema_version(path: Path) -> int:
    if not path.exists():
        return 0
    with connect(path) as conn:
        return conn.execute("PRAGMA user_version").fetchone()[0]


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connect(path: Path):
    """One short-lived connection; commits on success, always closes."""
    conn = sqlite3.connect(path, timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def rows(cursor) -> list[dict]:
    return [dict(r) for r in cursor.fetchall()]
