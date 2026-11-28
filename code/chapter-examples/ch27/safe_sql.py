"""Chapter 27 - A database tool that can only read what it's allowed to.

Defense in depth, all enforced by the database driver, not by the prompt:
  1. Read-only connection.
  2. An authorizer that allows only SELECT, on allowed tables and
     columns.
  3. One statement at a time, a row limit, and a time limit.
"""

import sqlite3
import threading
import time
from pathlib import Path

from create_db import DB_PATH

MAX_ROWS = 50
MAX_SECONDS = 2.0

# region policy
# What the model may read. Anything else is refused.
ALLOWED_COLUMNS = {
    "customers": {"id", "name", "country"},  # No "email": personal data.
    "products": {"id", "name", "category", "price_usd"},
    "orders": {"id", "customer_id", "order_date", "status"},
    "order_items": {"order_id", "product_id", "quantity"},
}
# endregion


# region authorizer
def authorizer(action, arg1, arg2, db_name, trigger):
    """SQLite calls this for every operation while preparing a query."""
    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ:  # arg1 = table, arg2 = column
        allowed = ALLOWED_COLUMNS.get(arg1)
        # An empty column name means "the table itself", as in COUNT(*).
        if allowed is not None and (arg2 in allowed or arg2 == ""):
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_FUNCTION:  # COUNT, SUM, DATE, ...
        return sqlite3.SQLITE_OK
    # INSERT, UPDATE, DELETE, DROP, CREATE, ATTACH, PRAGMA, ...: refuse.
    return sqlite3.SQLITE_DENY


# endregion


# region database
class ReadOnlyDatabase:
    def __init__(self, path: Path = DB_PATH):
        # mode=ro: the file is opened read-only by the operating system.
        # check_same_thread=False: agents run tools in worker threads.
        # The lock below makes sure only one query uses it at a time.
        self.conn = sqlite3.connect(
            f"file:{path}?mode=ro", uri=True, check_same_thread=False
        )
        self.lock = threading.Lock()
        self.conn.set_authorizer(authorizer)
        # Abort queries that run too long. SQLite calls the handler every
        # 1000 steps; returning a non-zero value stops the query.
        self.deadline = 0.0
        self.conn.set_progress_handler(
            lambda: int(time.monotonic() > self.deadline), 1000
        )

    def query(self, sql: str) -> dict:
        """Run ONE read-only query and return at most MAX_ROWS rows."""
        if not sql.strip().lower().startswith(("select", "with")):
            return {"error": "Only SELECT queries are allowed."}
        try:
            with self.lock:
                self.deadline = time.monotonic() + MAX_SECONDS
                # execute() refuses to run more than one statement.
                cursor = self.conn.execute(sql)
                columns = [d[0] for d in cursor.description]
                rows = cursor.fetchmany(MAX_ROWS + 1)
        except sqlite3.Error as error:
            # Denied operations and mistakes land here. The message helps
            # the model fix its query.
            return {"error": f"Query failed: {error}"}
        return {
            "columns": columns,
            "rows": [list(r) for r in rows[:MAX_ROWS]],
            "truncated": len(rows) > MAX_ROWS,
        }


# endregion


# region schema_text
def describe_schema() -> str:
    """The schema the model is allowed to see: allowed columns only."""
    return "\n".join(
        f"{table}({', '.join(sorted(columns))})"
        for table, columns in ALLOWED_COLUMNS.items()
    )


# endregion
