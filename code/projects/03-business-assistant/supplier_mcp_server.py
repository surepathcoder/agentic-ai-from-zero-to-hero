"""Project 3 - A supplier's MCP server: stock levels and purchase orders.

It stands in for an outside company's system, so it has its own data
and knows nothing about our agents. Clients start it over stdio.
"""

import json
from datetime import date
from pathlib import Path
from typing import Annotated

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

ORDERS_FILE = Path(__file__).with_name("purchase_orders.json")

# region server
mcp = FastMCP("supplier", log_level="WARNING")

CATALOG = {  # The supplier's own lead times, in days.
    "P-1": {"name": "Aurora ANC Headphones", "lead_days": 7},
    "P-2": {"name": "VoltMax 65W Charger", "lead_days": 3},
    "P-3": {"name": "Lumi Smart Bulb (4-pack)", "lead_days": 5},
}


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True))
def get_lead_time(
    product_id: Annotated[str, Field(description="e.g. P-1")],
) -> dict:
    """How many days the supplier needs to deliver a product."""
    item = CATALOG.get(product_id)
    if item is None:
        return {"error": f"Unknown product {product_id}"}
    return {"product_id": product_id, **item}


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=False))
def place_purchase_order(
    product_id: Annotated[str, Field(description="e.g. P-1")],
    quantity: Annotated[int, Field(gt=0, le=500)],
) -> dict:
    """Order stock from the supplier. This spends money."""
    if product_id not in CATALOG:
        return {"error": f"Unknown product {product_id}"}
    orders = (
        json.loads(ORDERS_FILE.read_text()) if ORDERS_FILE.exists() else []
    )
    po = {
        "po_number": f"PO-{len(orders) + 1:04d}",
        "product_id": product_id,
        "quantity": quantity,
        "date": date.today().isoformat(),
    }
    orders.append(po)
    ORDERS_FILE.write_text(json.dumps(orders, indent=2))
    return po


if __name__ == "__main__":
    mcp.run()
# endregion
