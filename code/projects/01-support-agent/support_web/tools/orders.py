"""Order and shipping tools. Every rule here is from the help center."""

import re
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated

from langchain.tools import ToolRuntime, tool
from pydantic import Field
from support_tools import Customer

from support_web.db import connect, now
from support_web.tools.common import (
    ORDER_ID,
    business_days_late,
    days_since_scan,
    expected_by,
    no_order,
    own_order,
    tracking_events,
)

CANCEL_WINDOW = timedelta(hours=1)  # Account and Orders FAQ.
LATE_GUARANTEE_DAYS = 3  # Shipping policy: delivery guarantee.
LOST_AFTER_DAYS = 7  # Shipping policy: no tracking movement for 7 days.
US_ZIP = re.compile(r"\b[A-Z]{2}\s+\d{5}(-\d{4})?\b")
CA_POSTAL = re.compile(r"\b[A-Z]{2}\s+[A-Z]\d[A-Z]\s?\d[A-Z]\d\b", re.I)


def make_order_tools(db_path: Path, today: Callable[[], date]):
    @tool
    def list_my_orders(runtime: ToolRuntime[Customer]) -> list[dict]:
        """List the customer's 10 most recent orders. Use it whenever the
        customer describes an order without giving its ID."""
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
        order_id: Annotated[str, ORDER_ID], runtime: ToolRuntime[Customer]
    ) -> dict:
        """Carrier tracking for one order: every scan, the expected date,
        and whether it is late or stuck."""
        with connect(db_path) as conn:
            order = own_order(conn, order_id, runtime.context.customer_id)
        if order is None:
            return no_order(order_id)
        result = {
            "order_id": order["id"],
            "item": order["item"],
            "status": order["status"],
            "tracking_number": order["tracking_number"],
            "ship_to": order["shipping_address"],
            "events": tracking_events(order),
        }
        if order["status"] in ("processing", "in_transit"):
            result["expected_by"] = expected_by(order).isoformat()
        if order["status"] in ("in_transit", "delivered"):
            result["business_days_late"] = business_days_late(
                order, today()
            )
        if order["status"] == "in_transit":
            result["days_without_scan"] = days_since_scan(order)
        return result

    @tool
    def cancel_order(
        order_id: Annotated[str, ORDER_ID], runtime: ToolRuntime[Customer]
    ) -> dict:
        """Cancel an order. Only possible within 1 hour of placing it,
        before it goes to the warehouse."""
        with connect(db_path) as conn:
            order = own_order(conn, order_id, runtime.context.customer_id)
            if order is None:
                return no_order(order_id)
            if order["status"] == "cancelled":
                return {"cancelled": True, "note": "Already cancelled."}
            age = datetime.now(timezone.utc) - datetime.fromisoformat(
                order["placed_at"]
            )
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
        return {
            "cancelled": True,
            "order_id": order["id"],
            "item": order["item"],
            "refund": round(order["total"], 2),
            "refund_to": "the original payment method",
        }

    @tool
    def change_shipping_address(
        order_id: Annotated[str, ORDER_ID],
        new_address: Annotated[
            str,
            Field(
                min_length=10,
                max_length=200,
                description="Full address: street, city, state or "
                "province code, ZIP or postal code",
            ),
        ],
        runtime: ToolRuntime[Customer],
    ) -> dict:
        """Change where an order is shipped. Only before it ships, and
        only to the US or Canada."""
        address = " ".join(new_address.split())
        with connect(db_path) as conn:
            order = own_order(conn, order_id, runtime.context.customer_id)
            if order is None:
                return no_order(order_id)
            if order["status"] != "processing":
                return {
                    "changed": False,
                    "reason": "The order has already shipped, so the "
                    "address can't be changed. A person can ask the "
                    "carrier to redirect it.",
                }
            if not (US_ZIP.search(address) or CA_POSTAL.search(address)):
                return {
                    "changed": False,
                    "reason": "We ship to the US and Canada only. Ask "
                    "for a full address with a state or province code "
                    "and a ZIP or postal code.",
                }
            if "p.o. box" in address.lower() and order["total"] > 500:
                return {
                    "changed": False,
                    "reason": "Orders over $500 can't ship to a P.O. box.",
                }
            conn.execute(
                "UPDATE orders SET shipping_address = ? WHERE id = ?",
                (address, order["id"]),
            )
        return {
            "changed": True,
            "order_id": order["id"],
            "old_address": order["shipping_address"],
            "new_address": address,
        }

    # region late_credit
    @tool
    def claim_late_delivery_credit(
        order_id: Annotated[str, ORDER_ID], runtime: ToolRuntime[Customer]
    ) -> dict:
        """Delivery guarantee: refund the shipping cost when a standard
        order is more than 3 business days late."""
        customer_id = runtime.context.customer_id
        with connect(db_path) as conn:
            order = own_order(conn, order_id, customer_id)
            if order is None:
                return no_order(order_id)
            if order["status"] not in ("in_transit", "delivered"):
                return {"credited": False, "reason": "Not shipped yet."}
            late = business_days_late(order, today())
            if late <= LATE_GUARANTEE_DAYS:
                return {
                    "credited": False,
                    "business_days_late": late,
                    "reason": "The guarantee applies when an order is "
                    "more than 3 business days late.",
                }
            if order["shipping_cost"] <= 0:
                return {
                    "credited": False,
                    "business_days_late": late,
                    "reason": "Shipping on this order was free, so there "
                    "is no shipping cost to refund.",
                }
            existing = conn.execute(
                "SELECT amount FROM credits WHERE order_id = ? AND "
                "reason = 'late_delivery'",
                (order["id"],),
            ).fetchone()
            if existing:
                return {
                    "credited": True,
                    "already_credited": True,
                    "amount": existing["amount"],
                }
            conn.execute(
                "INSERT INTO credits (customer_id, order_id, amount, "
                "reason, created_at) VALUES (?, ?, ?, 'late_delivery', ?)",
                (customer_id, order["id"], order["shipping_cost"], now()),
            )
        return {
            "credited": True,
            "order_id": order["id"],
            "amount": order["shipping_cost"],
            "business_days_late": late,
            "refund_to": "the original payment method, in 5-7 business "
            "days",
        }

    # endregion

    @tool
    def report_lost_package(
        order_id: Annotated[str, ORDER_ID], runtime: ToolRuntime[Customer]
    ) -> dict:
        """Open a carrier investigation when tracking has shown no
        movement for 7 days or more."""
        customer_id = runtime.context.customer_id
        with connect(db_path) as conn:
            order = own_order(conn, order_id, customer_id)
            if order is None:
                return no_order(order_id)
            quiet = days_since_scan(order)
            if order["status"] != "in_transit" or quiet is None:
                return {
                    "opened": False,
                    "reason": f"The order is {order['status']}, not in "
                    "transit. For a package marked delivered but missing, "
                    "escalate to a person.",
                }
            if quiet < LOST_AFTER_DAYS:
                return {
                    "opened": False,
                    "days_without_scan": quiet,
                    "reason": "We open an investigation after 7 days "
                    "with no tracking movement.",
                }
            existing = conn.execute(
                "SELECT id FROM tickets WHERE order_id = ? AND kind = "
                "'lost_package' AND status = 'open'",
                (order["id"],),
            ).fetchone()
            if existing:
                return {"opened": True, "ticket_id": existing["id"],
                        "already_open": True}  # fmt: skip
            ticket_id = conn.execute(
                "INSERT INTO tickets (customer_id, order_id, reason, "
                "created_at, kind) VALUES (?, ?, ?, ?, 'lost_package')",
                (customer_id, order["id"],
                 f"Carrier investigation: no scan for {quiet} days "
                 f"(tracking {order['tracking_number']})", now()),
            ).lastrowid  # fmt: skip
        return {
            "opened": True,
            "ticket_id": ticket_id,
            "days_without_scan": quiet,
            "next_step": "The carrier investigation takes up to 5 business "
            "days. Then we send a replacement or a refund.",
        }

    return [
        list_my_orders,
        track_order,
        cancel_order,
        change_shipping_address,
        claim_late_delivery_credit,
        report_lost_package,
    ]
