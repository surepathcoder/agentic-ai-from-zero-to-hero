"""Project 1 - The support agent's tools.

Business rules live HERE, in code, not in the prompt (Chapter 29's lesson).
"""

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Annotated

from langchain.tools import ToolRuntime, tool
from pydantic import Field

RETURN_WINDOW_DAYS = 30
CHANGE_OF_MIND_FEE = 6.00


@dataclass
class Customer:
    customer_id: str  # Set by your login system, never by the model.


# region rule
def return_eligibility(order: dict, today: date, faulty: bool) -> dict:
    """Apply the returns policy to one order (easy to test)."""
    if order["status"] != "delivered":
        return {
            "eligible": False,
            "reason": "The order hasn't been "
            "delivered yet, so there is nothing to return.",
        }
    days = (today - date.fromisoformat(order["delivered_on"])).days
    if days > RETURN_WINDOW_DAYS:
        if faulty:
            return {
                "eligible": False,
                "warranty_claim": True,
                "reason": f"Delivered {days} days ago, outside the "
                "30-day return window, but a faulty item is covered by "
                "the 1-year warranty.",
            }
        return {
            "eligible": False,
            "reason": f"Delivered {days} days ago; "
            "the 30-day return window has closed.",
        }
    if order["item_type"] == "earbuds" and order["opened"] and not faulty:
        return {
            "eligible": False,
            "reason": "Opened in-ear earbuds can't "
            "be returned for hygiene reasons unless they are faulty.",
        }
    return {
        "eligible": True,
        "days_since_delivery": days,
        "return_shipping_fee": 0.0 if faulty else CHANGE_OF_MIND_FEE,
    }  # fmt: skip


# endregion


# region tools
def make_tools(
    db_path: Path, store, today: Callable[[], date] = date.today
):
    def find_order(order_id: str, customer_id: str) -> dict | None:
        with sqlite3.connect(f"file:{db_path}?mode=ro", uri=True) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM orders WHERE id = ? AND customer_id = ?",
                (order_id.strip().upper(), customer_id),
            ).fetchone()
        return dict(row) if row else None

    @tool
    def search_help(
        question: Annotated[str, Field(description="What to look up")],
    ) -> list[dict]:
        """Search Northwind's help documents (policies, products, FAQ)."""
        return [
            {"chunk_id": d.id, "text": d.page_content}
            for d in store.similarity_search(question, k=3)
        ]

    @tool
    def get_my_order(
        order_id: Annotated[str, Field(pattern=r"^[A-Za-z]{3}-\d{4}$")],
        runtime: ToolRuntime[Customer],
    ) -> dict:
        """Get one of the current customer's orders."""
        order = find_order(order_id, runtime.context.customer_id)
        return order or {"error": f"No order {order_id} on this account."}

    @tool
    def check_return_eligibility(
        order_id: Annotated[str, Field(pattern=r"^[A-Za-z]{3}-\d{4}$")],
        item_is_faulty: bool,
        runtime: ToolRuntime[Customer],
    ) -> dict:
        """Decide whether an order can be returned. ALWAYS use this before
        telling a customer they can or can't return something."""
        order = find_order(order_id, runtime.context.customer_id)
        if order is None:
            return {"error": f"No order {order_id} on this account."}
        return return_eligibility(order, today(), item_is_faulty)

    @tool
    def escalate_to_human(
        reason: Annotated[str, Field(max_length=300)],
        runtime: ToolRuntime[Customer],
        order_id: str | None = None,
    ) -> str:
        """Hand the conversation to a human agent: for refunds, angry
        customers, or anything the tools can't resolve."""
        with sqlite3.connect(db_path) as conn:
            cursor = conn.execute(
                "INSERT INTO tickets (customer_id, order_id, reason, "
                "created_at) VALUES (?, ?, ?, ?)",
                (runtime.context.customer_id, order_id, reason,
                 datetime.now().isoformat(timespec="seconds")),
            )  # fmt: skip
        return f"Ticket #{cursor.lastrowid} created. A person will reply."

    return [search_help, get_my_order, check_return_eligibility,
            escalate_to_human]  # fmt: skip


# endregion
