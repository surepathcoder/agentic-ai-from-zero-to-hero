"""Chapter 12 - The Northwind tools, rewritten as LangChain tools.

Chapters 13-15 import these tools, so they are defined once, here.
"""

from typing import Literal

from langchain.tools import tool

# region data
ORDERS = {
    "ORD-1001": {
        "customer_id": "C-100",
        "status": "in_transit",
        "item": "Aurora ANC Headphones",
        "tracking_number": "TRK-55120",
    },
    "ORD-1002": {
        "customer_id": "C-100",
        "status": "delivered",
        "item": "VoltMax 65W Charger",
        "tracking_number": "TRK-55121",
    },
    "ORD-1003": {
        "customer_id": "C-200",
        "status": "processing",
        "item": "Lumi Smart Bulb (4-pack)",
        "tracking_number": None,
    },
}

TRACKING = {
    "TRK-55120": [
        {"time": "2 days ago", "event": "Departed regional hub"},
        {"time": "1 day ago", "event": "Delayed: severe weather"},
    ],
    "TRK-55121": [
        {"time": "5 days ago", "event": "Delivered to front door"}
    ],
}

POLICIES = {
    "returns": "Items can be returned within 30 days of delivery if unused "
    "and in original packaging. Refunds take 5-7 business days.",
    "shipping": "Standard shipping takes 3-5 business days. Weather delays "
    "are not covered by the delivery guarantee.",
    "warranty": "All electronics have a 1-year limited warranty covering "
    "manufacturing defects.",
}
# endregion


# region order_tool
@tool(parse_docstring=True)
def get_order_status(order_id: str) -> dict:
    """Get an order's status, item, and tracking number.

    Args:
        order_id: The order ID, for example ORD-1001.
    """
    order = ORDERS.get(order_id.strip().upper())
    if order is None:
        return {"error": f"No order found with ID {order_id}."}
    return {"order_id": order_id, **order}


# endregion


# region other_tools
@tool(parse_docstring=True)
def get_tracking_events(tracking_number: str) -> dict:
    """Get the carrier's latest tracking events. Use this to explain delays.

    Args:
        tracking_number: The tracking number, for example TRK-55120.
    """
    events = TRACKING.get(tracking_number.strip().upper())
    if events is None:
        return {"error": f"No tracking data for {tracking_number}."}
    return {"tracking_number": tracking_number, "events": events}


@tool(parse_docstring=True)
def search_policies(
    topic: Literal["returns", "shipping", "warranty"],
) -> dict:
    """Look up one of the store's policies.

    Args:
        topic: Which policy to read.
    """
    return {"topic": topic, "policy": POLICIES[topic]}


TOOLS = [get_order_status, get_tracking_events, search_policies]
# endregion
