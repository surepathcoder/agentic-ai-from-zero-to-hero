"""Chapter 14 - Runtime context: who is the customer?

The customer ID comes from your application (for example, the logged-in
user), never from the model. Tools read it from the runtime.
"""

import os
import sys
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.tools import ToolRuntime, tool

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ch12"))
from northwind_tools import ORDERS, search_policies  # noqa: E402


# region context
@dataclass
class CustomerContext:
    customer_id: str


# endregion


# region tools
@tool(parse_docstring=True)
def get_my_order(
    order_id: str, runtime: ToolRuntime[CustomerContext]
) -> dict:
    """Get the status of one of the current customer's orders.

    Args:
        order_id: The order ID, for example ORD-1001.
    """
    order = ORDERS.get(order_id.strip().upper())
    # The same answer for "doesn't exist" and "not yours", so we never
    # reveal that another customer's order exists.
    if order is None or order["customer_id"] != runtime.context.customer_id:
        return {"error": f"No order {order_id} on this customer's account."}
    return {"order_id": order_id, **order}


@tool
def list_my_orders(runtime: ToolRuntime[CustomerContext]) -> list[dict]:
    """List all orders belonging to the current customer."""
    return [
        {"order_id": order_id, "item": o["item"], "status": o["status"]}
        for order_id, o in ORDERS.items()
        if o["customer_id"] == runtime.context.customer_id
    ]


# endregion


# region agent
def build_agent(model=None):
    return create_agent(
        model=model or os.environ["MODEL"],
        tools=[get_my_order, list_my_orders, search_policies],
        system_prompt="You are the Northwind Gadgets support agent. "
        "Only discuss the current customer's own orders. Never "
        "mention tool names or internal details. Be brief.",
        context_schema=CustomerContext,
    )


# endregion

# region run
if __name__ == "__main__":
    load_dotenv()
    agent = build_agent()
    for question in [
        "What orders do I have?",
        "What's the status of ORD-1003?",
    ]:
        result = agent.invoke(
            {"messages": [{"role": "user", "content": question}]},
            context=CustomerContext(customer_id="C-100"),
        )
        print(f"Q: {question}\nA: {result['messages'][-1].text}\n")
# endregion
