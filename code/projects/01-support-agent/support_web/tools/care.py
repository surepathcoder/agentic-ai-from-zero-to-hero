"""Returns, warranty, and price-match tools. The policy decides, in code."""

import secrets
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Annotated

from langchain.tools import ToolRuntime, tool
from pydantic import Field
from support_tools import Customer, return_eligibility

from support_web.db import connect, now
from support_web.tools.common import (
    ORDER_ID,
    no_order,
    own_order,
    placed_date,
)

WARRANTY_DAYS = 365  # Warranty: 1 year from delivery.
PRICE_MATCH_DAYS = 14  # FAQ: within 14 days of purchase.
# FAQ: "a major US or Canadian retailer". Marketplace sellers excluded.
MAJOR_RETAILERS = {
    "amazon", "best buy", "walmart", "target", "costco", "staples",
    "b&h", "newegg", "canadian tire", "the source", "london drugs",
}  # fmt: skip


def make_care_tools(db_path: Path, today: Callable[[], date]):
    @tool
    def start_return(
        order_id: Annotated[str, ORDER_ID],
        item_is_faulty: bool,
        runtime: ToolRuntime[Customer],
    ) -> dict:
        """Create a return authorization (RA) number, if the returns
        policy allows it. Only after the customer confirms they want to
        return the item."""
        customer_id = runtime.context.customer_id
        with connect(db_path) as conn:
            order = own_order(conn, order_id, customer_id)
            if order is None:
                return no_order(order_id)
            existing = conn.execute(
                "SELECT ra_number, fee FROM returns WHERE order_id = ?",
                (order["id"],),
            ).fetchone()
            if existing:
                return {
                    "created": True,
                    "already_started": True,
                    "order_id": order["id"],
                    **dict(existing),
                }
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
            "order_id": order["id"],
            "item": order["item"],
            "ra_number": ra_number,
            "return_shipping_fee": fee,
            "refund_estimate": round(order["total"] - fee, 2),
            "ship_to": "Northwind Returns, 1200 Logistics Way, Reno, NV "
            "89502",
            "next_step": "Write the RA number on the package and send it "
            "within 14 days. The refund takes 5-7 business days after "
            "we receive it.",
        }

    @tool
    def start_warranty_claim(
        order_id: Annotated[str, ORDER_ID],
        problem: Annotated[str, Field(min_length=5, max_length=500)],
        accidental_damage: Annotated[
            bool, Field(description="Dropped, water, or other accidents")
        ],
        runtime: ToolRuntime[Customer],
    ) -> dict:
        """Open a warranty claim for a manufacturing defect within 1 year
        of delivery. Accidental damage is not covered."""
        customer_id = runtime.context.customer_id
        with connect(db_path) as conn:
            order = own_order(conn, order_id, customer_id)
            if order is None:
                return no_order(order_id)
            if order["status"] != "delivered":
                return {"opened": False, "reason": "Not delivered yet."}
            age = (today() - date.fromisoformat(order["delivered_on"])).days
            if age > WARRANTY_DAYS:
                return {
                    "opened": False,
                    "reason": f"Delivered {age} days ago; the 1-year "
                    "warranty has ended.",
                }
            if accidental_damage:
                return {
                    "opened": False,
                    "reason": "Accidental damage (drops, water) isn't "
                    "covered by the standard warranty. Northwind Care+ "
                    "covers one accidental-damage repair per year.",
                }
            ticket_id = conn.execute(
                "INSERT INTO tickets (customer_id, order_id, reason, "
                "created_at, kind) VALUES (?, ?, ?, ?, 'warranty')",
                (customer_id, order["id"], f"Warranty: {problem}", now()),
            ).lastrowid
        return {
            "opened": True,
            "ticket_id": ticket_id,
            "order_id": order["id"],
            "item": order["item"],
            "warranty_days_left": WARRANTY_DAYS - age,
            "next_step": "Our team reviews the claim (a short video of "
            "the problem helps). Approved claims get a replacement of the "
            "same model.",
        }

    @tool
    def request_price_match(
        order_id: Annotated[str, ORDER_ID],
        retailer: Annotated[str, Field(max_length=80)],
        competitor_price: Annotated[float, Field(gt=0)],
        marketplace_or_clearance: Annotated[
            bool,
            Field(
                description="True if sold by a marketplace seller or "
                "as a clearance sale"
            ),  # fmt: skip
        ],
        runtime: ToolRuntime[Customer],
    ) -> dict:
        """Request a price match: a lower price for the identical item
        at a major US or Canadian retailer, within 14 days of purchase.
        Staff verify the price before refunding the difference."""
        customer_id = runtime.context.customer_id
        with connect(db_path) as conn:
            order = own_order(conn, order_id, customer_id)
            if order is None:
                return no_order(order_id)
            price = conn.execute(
                "SELECT price FROM products WHERE item = ?",
                (order["item"],),
            ).fetchone()["price"]
            days = (today() - placed_date(order)).days
            name = retailer.strip().lower()
            refusal = None
            if days > PRICE_MATCH_DAYS:
                refusal = f"Bought {days} days ago; price matching is "
                refusal += "only within 14 days of purchase."
            elif marketplace_or_clearance:
                refusal = "Marketplace sellers and clearance sales are "
                refusal += "excluded."
            elif not any(r in name for r in MAJOR_RETAILERS):
                refusal = f"{retailer} isn't on our list of major US or "
                refusal += "Canadian retailers."
            elif competitor_price >= price:
                refusal = f"${competitor_price:.2f} isn't lower than our "
                refusal += f"price of ${price:.2f}."
            if refusal:
                return {"requested": False, "reason": refusal}
            difference = round(price - competitor_price, 2)
            ticket_id = conn.execute(
                "INSERT INTO tickets (customer_id, order_id, reason, "
                "created_at, kind) VALUES (?, ?, ?, ?, 'price_match')",
                (customer_id, order["id"],
                 f"Price match: {retailer} ${competitor_price:.2f} vs "
                 f"${price:.2f} (difference ${difference:.2f})", now()),
            ).lastrowid  # fmt: skip
        return {
            "requested": True,
            "ticket_id": ticket_id,
            "order_id": order["id"],
            "our_price": price,
            "competitor_price": competitor_price,
            "difference": difference,
            "next_step": "A team member checks the competitor's price "
            "(usually within 1 business day), then refunds the difference.",
        }

    return [start_return, start_warranty_claim, request_price_match]
