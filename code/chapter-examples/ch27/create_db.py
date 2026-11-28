"""Chapter 27 - Create a small SQLite database for the Northwind store.

Run once:  uv run python create_db.py
"""

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[2] / "data" / "northwind.db"

# region schema
SCHEMA = """
CREATE TABLE customers (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL,          -- personal data: never shown to the model
    country TEXT NOT NULL
);
CREATE TABLE products (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    price_usd REAL NOT NULL
);
CREATE TABLE orders (
    id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL REFERENCES customers(id),
    order_date TEXT NOT NULL,     -- ISO format: YYYY-MM-DD
    status TEXT NOT NULL
);
CREATE TABLE order_items (
    order_id TEXT NOT NULL REFERENCES orders(id),
    product_id TEXT NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL
);
"""
# endregion

CUSTOMERS = [
    ("C-100", "Alex Rivera", "alex@example.com", "US"),
    ("C-200", "Sam Patel", "sam@example.com", "CA"),
    ("C-300", "Priya Shah", "priya@example.com", "US"),
]
PRODUCTS = [
    ("P-1", "Aurora ANC Headphones", "audio", 149.00),
    ("P-2", "VoltMax 65W Charger", "power", 39.00),
    ("P-3", "Lumi Smart Bulb (4-pack)", "smart-home", 29.00),
]
ORDERS = [
    ("ORD-1001", "C-100", "2026-11-20", "in_transit"),
    ("ORD-1002", "C-100", "2026-11-02", "delivered"),
    ("ORD-1003", "C-200", "2026-11-25", "processing"),
    ("ORD-1004", "C-300", "2026-10-14", "delivered"),
    ("ORD-1005", "C-200", "2026-11-11", "delivered"),
    ("ORD-1006", "C-300", "2026-11-18", "delivered"),
]
ITEMS = [
    ("ORD-1001", "P-1", 1),
    ("ORD-1002", "P-2", 2),
    ("ORD-1003", "P-3", 1),
    ("ORD-1004", "P-1", 1),
    ("ORD-1004", "P-2", 1),
    ("ORD-1005", "P-2", 3),
    ("ORD-1006", "P-3", 2),
]


def create(path: Path = DB_PATH) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)  # Start fresh.
    with sqlite3.connect(path) as conn:
        conn.executescript(SCHEMA)
        conn.executemany(
            "INSERT INTO customers VALUES (?,?,?,?)", CUSTOMERS
        )
        conn.executemany("INSERT INTO products VALUES (?,?,?,?)", PRODUCTS)
        conn.executemany("INSERT INTO orders VALUES (?,?,?,?)", ORDERS)
        conn.executemany("INSERT INTO order_items VALUES (?,?,?)", ITEMS)
    return path


if __name__ == "__main__":
    print(f"Created {create()}")
