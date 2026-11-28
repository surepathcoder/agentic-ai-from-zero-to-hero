"""Chapter 20 - Human approval for an LLM agent's sensitive tool."""

import os

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

ISSUED: list[str] = []


# region tools
@tool(parse_docstring=True)
def get_order_total(order_id: str) -> dict:
    """Get the amount the customer paid for an order, in US dollars.

    Args:
        order_id: The order ID, for example ORD-1002.
    """
    totals = {"ORD-1001": 149.00, "ORD-1002": 39.00}
    if order_id not in totals:
        return {"error": f"No order {order_id}."}
    return {"order_id": order_id, "usd": totals[order_id]}


@tool(parse_docstring=True)
def issue_refund(order_id: str, amount: float) -> str:
    """Refund money to the customer. Requires manager approval.

    Args:
        order_id: The order to refund.
        amount: Amount in US dollars.
    """
    ISSUED.append(f"{order_id}: ${amount:.2f}")
    return f"Refund of ${amount:.2f} issued for {order_id}."


# endregion


# region agent
def build_agent(model=None):
    return create_agent(
        model=model or os.environ["MODEL"],
        tools=[get_order_total, issue_refund],
        system_prompt="You are the Northwind Gadgets refunds agent. "
        "Look up the order total, then issue a refund for it. Be brief.",
        middleware=[
            HumanInTheLoopMiddleware(
                # Pause before issue_refund. Reading data needs no approval.
                interrupt_on={
                    "issue_refund": {
                        "allowed_decisions": ["approve", "edit", "reject"]
                    },
                    "get_order_total": False,
                }
            )
        ],
        checkpointer=InMemorySaver(),  # Required for pausing.
    )


# endregion

# region run
if __name__ == "__main__":
    load_dotenv()
    agent = build_agent()
    config = {"configurable": {"thread_id": "refund-1"}}
    question = "My ORD-1002 charger arrived broken. Refund me."
    result = agent.invoke(
        {"messages": [{"role": "user", "content": question}]}, config
    )

    # The agent paused before issue_refund. Show what it wants to do.
    request = result["__interrupt__"][0].value
    for action in request["action_requests"]:
        print(f"Agent wants: {action['name']}({action['args']})")

    # A manager approves. (Try {"type": "reject", "message": "..."}.)
    result = agent.invoke(
        Command(resume={"decisions": [{"type": "approve"}]}), config
    )
    print("Agent:", result["messages"][-1].text)
    print("Refunds issued:", ISSUED)
# endregion
