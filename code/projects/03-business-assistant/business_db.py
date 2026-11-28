"""Project 3 - The business database: setup, safe reads, and audit log.

Run once:  uv run python business_db.py
"""

import json
import os
from datetime import datetime

import psycopg

OWNER_URL = os.getenv(
    "BUSINESS_OWNER_URL",
    "postgresql://owner:owner_dev@localhost:5435/business",
)
READER_URL = os.getenv(
    "BUSINESS_READER_URL",
    "postgresql://agent_reader:reader_dev@localhost:5435/business",
)
MAX_ROWS = 50

# region setup
SETUP_SQL = """
DROP TABLE IF EXISTS order_items, orders, customers, products, audit_log;
CREATE TABLE customers (id TEXT PRIMARY KEY, name TEXT, email TEXT,
                        country TEXT);
CREATE TABLE products (id TEXT PRIMARY KEY, name TEXT, category TEXT,
                       price_usd NUMERIC(8,2), stock INTEGER);
CREATE TABLE orders (id TEXT PRIMARY KEY, customer_id TEXT,
                     order_date DATE, status TEXT);
CREATE TABLE order_items (order_id TEXT, product_id TEXT, quantity INT);
CREATE TABLE audit_log (id SERIAL PRIMARY KEY, at TIMESTAMP, user_id TEXT,
                        role TEXT, tool TEXT, args JSONB, outcome TEXT);

INSERT INTO customers VALUES
  ('C-100','Alex Rivera','alex@example.com','US'),
  ('C-200','Sam Patel','sam@example.com','CA'),
  ('C-300','Priya Shah','priya@example.com','US');
INSERT INTO products VALUES
  ('P-1','Aurora ANC Headphones','audio',149.00,3),
  ('P-2','VoltMax 65W Charger','power',39.00,40),
  ('P-3','Lumi Smart Bulb (4-pack)','smart-home',29.00,0);
INSERT INTO orders VALUES
  ('ORD-1001','C-100','2026-11-20','in_transit'),
  ('ORD-1002','C-100','2026-11-02','delivered'),
  ('ORD-1003','C-200','2026-11-25','processing'),
  ('ORD-1004','C-300','2026-10-14','delivered'),
  ('ORD-1005','C-200','2026-11-11','delivered'),
  ('ORD-1006','C-300','2026-11-18','delivered');
INSERT INTO order_items VALUES
  ('ORD-1001','P-1',1),('ORD-1002','P-2',2),('ORD-1003','P-3',1),
  ('ORD-1004','P-1',1),('ORD-1004','P-2',1),('ORD-1005','P-2',3),
  ('ORD-1006','P-3',2);
"""

# The agent's own login: read-only, no emails, 2-second queries.
READER_SQL = """
DO $$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'agent_reader') THEN
    CREATE ROLE agent_reader LOGIN PASSWORD 'reader_dev';
  END IF;
END $$;
GRANT SELECT ON products, orders, order_items TO agent_reader;
GRANT SELECT (id, name, country) ON customers TO agent_reader;
ALTER ROLE agent_reader SET statement_timeout = '2s';
ALTER ROLE agent_reader SET default_transaction_read_only = on;
"""


def setup() -> None:
    with psycopg.connect(OWNER_URL, autocommit=True) as conn:
        conn.execute(SETUP_SQL)
        conn.execute(READER_SQL)


# endregion


# region read
def run_readonly_query(sql: str) -> dict:
    """Run one query as agent_reader. The DATABASE enforces the rules."""
    try:
        with psycopg.connect(READER_URL) as conn:
            cursor = conn.execute(sql)
            columns = [c.name for c in cursor.description or []]
            rows = cursor.fetchmany(MAX_ROWS + 1)
    except psycopg.Error as error:
        return {"error": f"Query failed: {error}".strip()}
    return {
        "columns": columns,
        "rows": [[str(v) for v in row] for row in rows[:MAX_ROWS]],
        "truncated": len(rows) > MAX_ROWS,
    }


# endregion


# region audit
class PostgresAuditLog:
    def record(self, user_id, role, tool, args, outcome) -> None:
        with psycopg.connect(OWNER_URL) as conn:
            conn.execute(
                "INSERT INTO audit_log (at, user_id, role, tool, args, "
                "outcome) VALUES (%s, %s, %s, %s, %s, %s)",
                (datetime.now(), user_id, role, tool, json.dumps(args),
                 outcome),
            )  # fmt: skip


# endregion

if __name__ == "__main__":
    setup()
    print(run_readonly_query("SELECT name, stock FROM products"))
    print(run_readonly_query("SELECT email FROM customers"))
    print(run_readonly_query("DELETE FROM orders"))
