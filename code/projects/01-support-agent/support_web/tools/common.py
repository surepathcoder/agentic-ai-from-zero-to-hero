"""Helpers shared by the tools: order lookup, dates, tracking events."""

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from pydantic import Field

EASTERN = ZoneInfo("America/New_York")  # Support hours are Eastern Time.
ORDER_ID = Field(
    pattern=r"^[A-Za-z]{3}-\d{4}$", description="For example ORD-1001"
)
DELIVERY_DAYS = 5  # Standard shipping: 3-5 business days.


def own_order(conn, order_id: str, customer_id: str) -> dict | None:
    """The order, only if it belongs to this customer (never trust IDs)."""
    row = conn.execute(
        "SELECT * FROM orders WHERE id = ? AND customer_id = ?",
        (order_id.strip().upper(), customer_id),
    ).fetchone()
    return dict(row) if row else None


def no_order(order_id: str) -> dict:
    return {"error": f"No order {order_id} on this account."}


def add_business_days(start: date, days: int) -> date:
    current = start
    while days:
        current += timedelta(days=1)
        if current.weekday() < 5:
            days -= 1
    return current


def business_days_between(start: date, end: date) -> int:
    """Business days after start, up to and including end."""
    count, current = 0, start
    while current < end:
        current += timedelta(days=1)
        if current.weekday() < 5:
            count += 1
    return count


def placed_date(order: dict) -> date:
    return datetime.fromisoformat(order["placed_at"]).date()


def expected_by(order: dict) -> date:
    return add_business_days(placed_date(order), DELIVERY_DAYS)


def business_days_late(order: dict, today: date) -> int:
    arrived = (
        date.fromisoformat(order["delivered_on"])
        if order["delivered_on"]
        else today
    )
    return max(0, business_days_between(expected_by(order), arrived))


def days_since_scan(order: dict, now: datetime | None = None) -> int | None:
    if not order["last_scan_at"]:
        return None
    now = now or datetime.now(timezone.utc)
    return (now - datetime.fromisoformat(order["last_scan_at"])).days


def tracking_events(order: dict) -> list[dict]:
    """A plausible carrier history built from the order's dates."""
    placed = datetime.fromisoformat(order["placed_at"])
    events = [{"at": placed.isoformat(), "event": "Order placed"}]
    if order["status"] == "cancelled":
        return events + [{"at": None, "event": "Order cancelled"}]
    if order["status"] == "processing":
        return events
    last = datetime.fromisoformat(order["last_scan_at"])
    shipped = min(placed + timedelta(hours=20), last)
    events.append({"at": shipped.isoformat(), "event": "Shipped from "
                   "Northwind warehouse, Reno NV"})  # fmt: skip
    hub = shipped + timedelta(days=1)
    if hub < last:
        events.append({"at": hub.isoformat(), "event": "Arrived at "
                       "regional sorting hub"})  # fmt: skip
    if order["status"] == "delivered":
        events.append({"at": (last - timedelta(hours=5)).isoformat(),
                       "event": "Out for delivery"})  # fmt: skip
        events.append({"at": last.isoformat(), "event": "Delivered"})
    else:
        events.append({"at": last.isoformat(), "event": "In transit to "
                       "your local delivery station"})  # fmt: skip
    return events
