"""Tools the web app adds to the book's four.

Same rule as the book: business rules live in code. The model can ask to
start a return or cancel an order, but only these functions decide.
"""

import secrets
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated

from langchain.tools import ToolRuntime, tool
from pydantic import Field
from support_tools import Customer, return_eligibility

from support_web.db import connect, now

CANCEL_WINDOW = timedelta(hours=1)  # Account and Orders FAQ.
ORDER_ID = Field(pattern=r"^[A-Za-z]{3}-\d{4}$")


def add_business_days(start: date, days: int) -> date:
    current = start
    while days:
        current += timedelta(days=1)
        if current.weekday() < 5:
            days -= 1
    return current


def make_extra_tools(db_path: Path, today: Callable[[], date] = date.today):
    def own_order(conn, order_id: str, customer_id: str) -> dict | None:
        row = conn.execute(
            "SELECT * FROM orders WHERE id = ? AND customer_id = ?",
            (order_id.strip().upper(), customer_id),
        ).fetchone()
        return dict(row) if row else None

    @tool
    def list_my_orders(runtime: ToolRuntime[Customer]) -> list[dict]:
        """List the current customer's 10 most recent orders. Use it when
        the customer doesn't give an order ID."""
        with connect(db_path) as conn:
            found = conn.execute(
                "SELECT id, item, status, placed_at, delivered_on, total "
                "FROM orders WHERE customer_id = ? "
                "ORDER BY placed_at DESC LIMIT 10",
                (runtime.context.customer_id,),
            ).fetchall()
        return [dict(r) for r in found]

    @tool
    def track_order(
        order_id: Annotated[str, ORDER_ID],
        runtime: ToolRuntime[Customer],
    ) -> dict:
        """Shipping status, tracking number, and expected delivery date
        for one of the current customer's orders."""
        with connect(db_path) as conn:
            order = own_order(conn, order_id, runtime.context.customer_id)
        if order is None:
            return {"error": f"No order {order_id} on this account."}
        placed = datetime.fromisoformat(order["placed_at"]).date()
        result = {
            "order_id": order["id"],
            "status": order["status"],
            "carrier": "Northwind Standard (3-5 business days)",
            "tracking_number": order["tracking_number"],
        }
        if order["status"] == "delivered":
            result["delivered_on"] = order["delivered_on"]
        elif order["status"] != "cancelled":
            latest = add_business_days(placed, 5)
            result["expected_by"] = latest.isoformat()
            result["late"] = today() > latest
        return result

    @tool
    def start_return(
        order_id: Annotated[str, ORDER_ID],
        item_is_faulty: bool,
        runtime: ToolRuntime[Customer],
    ) -> dict:
        """Create a return authorization (RA) number, if the returns
        policy allows it. Only use it when the customer asks to return."""
        customer_id = runtime.context.customer_id
        with connect(db_path) as conn:
            order = own_order(conn, order_id, customer_id)
            if order is None:
                return {"error": f"No order {order_id} on this account."}
            existing = conn.execute(
                "SELECT ra_number, fee FROM returns WHERE order_id = ?",
                (order["id"],),
            ).fetchone()
            if existing:
                return {"already_started": True, **dict(existing)}
            decision = return_eligibility(order, today(), item_is_faulty)
            if not decision["eligible"]:
                return {"created": False, **decision}
            ra_number = f"RA-{secrets.randbelow(900000) + 100000}"
            fee = decision["return_shipping_fee"]
            conn.execute(
                "INSERT INTO returns (ra_number, order_id, customer_id, "
                "faulty, fee, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (ra_number, order["id"], customer_id,
                 int(item_is_faulty), fee, now()),
            )  # fmt: skip
        return {
            "created": True,
            "ra_number": ra_number,
            "return_shipping_fee": fee,
            "next_step": "Write the RA number on the package and send it "
            "within 14 days. The refund takes 5-7 business days after "
            "we receive it.",
        }

    @tool
    def cancel_order(
        order_id: Annotated[str, ORDER_ID],
        runtime: ToolRuntime[Customer],
    ) -> dict:
        """Cancel an order. Only possible within 1 hour of placing it,
        before it goes to the warehouse."""
        with connect(db_path) as conn:
            order = own_order(conn, order_id, runtime.context.customer_id)
            if order is None:
                return {"error": f"No order {order_id} on this account."}
            placed = datetime.fromisoformat(order["placed_at"])
            age = datetime.now(timezone.utc) - placed
            if order["status"] == "cancelled":
                return {"cancelled": True, "note": "Already cancelled."}
            if order["status"] != "processing" or age > CANCEL_WINDOW:
                return {
                    "cancelled": False,
                    "reason": "Orders can only be cancelled within 1 hour"
                    " of being placed. This one has gone to the warehouse,"
                    " so it has to be returned after delivery instead.",
                }
            conn.execute(
                "UPDATE orders SET status = 'cancelled' WHERE id = ?",
                (order["id"],),
            )
        return {"cancelled": True, "refund": f"${order['total']:.2f}"}

    return [list_my_orders, track_order, start_return, cancel_order]
