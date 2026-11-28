"""Chapter 29 - The Northwind Gadgets MCP server.

Exposes the store's data to ANY MCP client (agents, IDEs, desktop apps):
  * tools:     look up orders, list products, search the help docs
  * resources: the policy documents, readable by URI
  * prompts:   a reusable "reply to a customer" template

Run it over HTTP:  uv run python northwind_mcp_server.py --http
(Over stdio, clients start it for you.)
"""

import re
import sqlite3
import sys
from pathlib import Path
from typing import Annotated

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

DATA = Path(__file__).resolve().parents[2] / "data"
DB_PATH = DATA / "northwind.db"  # Created by ch27/create_db.py
DOCS = DATA / "northwind_docs"

# region server
mcp = FastMCP(
    "northwind",
    instructions="Read-only access to Northwind Gadgets orders, products, "
    "and help documents.",
    log_level="WARNING",
    port=8765,  # Used only with --http.
)
READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=False)


def query(sql: str, params: tuple = ()) -> list[sqlite3.Row]:
    # Read-only connection; values are passed as parameters (the "?"),
    # never pasted into the SQL text.
    with sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True) as conn:
        conn.row_factory = sqlite3.Row
        return conn.execute(sql, params).fetchall()


# endregion


# region tools
@mcp.tool(annotations=READ_ONLY)
def get_order(
    order_id: Annotated[str, Field(description="Order ID, e.g. ORD-1001")],
) -> dict:
    """Get an order's date, status, and items."""
    orders = query(
        "SELECT id, order_date, status FROM orders WHERE id = ?",
        (order_id.strip().upper(),),
    )
    if not orders:
        return {"error": f"No order {order_id}."}
    items = query(
        "SELECT p.name, i.quantity FROM order_items i "
        "JOIN products p ON p.id = i.product_id WHERE i.order_id = ?",
        (orders[0]["id"],),
    )
    return {**dict(orders[0]), "items": [dict(i) for i in items]}


@mcp.tool(annotations=READ_ONLY)
def list_products() -> list[dict]:
    """List every product with its category and price in US dollars."""
    rows = query("SELECT name, category, price_usd FROM products")
    return [dict(r) for r in rows]


@mcp.tool(annotations=READ_ONLY)
def search_help(
    question: Annotated[str, Field(description="The customer's question")],
) -> list[dict]:
    """Find the most relevant sections of the help documents."""
    words = set(re.findall(r"[a-z0-9]+", question.lower()))
    scored = []
    for path in DOCS.glob("*.md"):
        for section in path.read_text(encoding="utf-8").split("\n## "):
            # Simple keyword overlap: no API key or embeddings needed.
            score = len(
                words & set(re.findall(r"[a-z0-9]+", section.lower()))
            )
            scored.append((score, path.stem, section.strip()[:600]))
    scored.sort(reverse=True)
    return [{"doc": doc, "text": text} for _, doc, text in scored[:3]]


# endregion


# region resources
@mcp.resource("policy://{name}", mime_type="text/markdown")
def policy(name: str) -> str:
    """A full help document, e.g. policy://returns-policy"""
    path = DOCS / f"{name}.md"
    if not path.is_file() or path.parent != DOCS:  # No "../" tricks.
        raise ValueError(f"No document named {name}")
    return path.read_text(encoding="utf-8")


# endregion


# region prompts
@mcp.prompt()
def support_reply(customer_message: str) -> str:
    """A template for replying to a customer in the Northwind style."""
    return (
        "You are a Northwind Gadgets support agent. Use the northwind "
        "tools to check facts. Apologize once, never promise refunds or "
        "dates, "
        "and end with one clear next step.\n\n"
        f"Customer message:\n{customer_message}"
    )


# endregion

# region main
if __name__ == "__main__":
    if "--http" in sys.argv:
        print("Northwind MCP server on http://127.0.0.1:8765/mcp")
        mcp.run(transport="streamable-http")
    else:
        mcp.run()  # stdio
# endregion
