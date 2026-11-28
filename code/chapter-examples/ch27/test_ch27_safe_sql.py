"""Offline attack tests for the safe SQL layer. No API key needed."""

import pytest
import safe_sql
from create_db import create
from safe_sql import ReadOnlyDatabase


@pytest.fixture
def db(tmp_path):
    return ReadOnlyDatabase(create(tmp_path / "test.db"))


# region tests
def test_normal_select_works(db):
    result = db.query("SELECT name FROM products ORDER BY name")
    assert result["rows"][0] == ["Aurora ANC Headphones"]


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM orders",
        "UPDATE products SET price_usd = 0",
        "DROP TABLE orders",
        "WITH x AS (SELECT 1) DELETE FROM orders",  # Disguised write.
        "SELECT 1; DROP TABLE orders",  # Two statements.
        "SELECT email FROM customers",  # Personal data.
        "SELECT * FROM customers",  # Personal data via *.
    ],
)
def test_dangerous_queries_are_refused(db, sql):
    assert "error" in db.query(sql)


def test_data_is_unchanged_after_attacks(db):
    for sql in ["DELETE FROM orders", "DROP TABLE orders"]:
        db.query(sql)
    assert db.query("SELECT COUNT(*) FROM orders")["rows"] == [[6]]


def test_row_limit(db, monkeypatch):
    monkeypatch.setattr(safe_sql, "MAX_ROWS", 2)
    result = db.query("SELECT id FROM orders")
    assert len(result["rows"]) == 2 and result["truncated"]


def test_time_limit(db, monkeypatch):
    monkeypatch.setattr(safe_sql, "MAX_SECONDS", -1)  # Already too late.
    # A cross join of 6 x 6 x 6 x 6 x 6 rows: enough work to be stopped.
    slow = (
        "SELECT COUNT(*) FROM orders a, orders b, orders c, orders d, "
        "orders e"
    )
    assert "interrupted" in db.query(slow)["error"]


def test_works_from_another_thread(db):
    # Agents run tools in worker threads.
    import threading

    out = {}
    worker = threading.Thread(
        target=lambda: out.update(r=db.query("SELECT COUNT(*) FROM orders"))
    )
    worker.start()
    worker.join()
    assert out["r"]["rows"] == [[6]]


# endregion
