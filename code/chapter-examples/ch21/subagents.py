"""Chapter 21 - A supervisor agent that delegates to subagents."""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.tools import tool

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ch12"))
from northwind_tools import (  # noqa: E402
    get_order_status,
    get_tracking_events,
    search_policies,
)


# region subagents
def build_team(model=None):
    model = model or os.environ["MODEL"]

    # Each specialist has only the tools it needs.
    orders_agent = create_agent(
        model=model,
        tools=[get_order_status, get_tracking_events],
        system_prompt="You are the orders specialist. Look up orders and "
        "tracking. Report facts only, in two sentences.",
        name="orders_agent",
    )
    policy_agent = create_agent(
        model=model,
        tools=[search_policies],
        system_prompt="You are the policy specialist. Quote the relevant "
        "store policy accurately, in two sentences.",
        name="policy_agent",
    )
    # endregion

    # region wrappers
    # Wrap each subagent as a tool the supervisor can call.
    @tool(parse_docstring=True)
    def ask_orders_team(question: str) -> str:
        """Ask the orders specialist about order status or delivery.

        Args:
            question: A self-contained question, including order IDs.
        """
        result = orders_agent.invoke(
            {"messages": [{"role": "user", "content": question}]}
        )
        return result["messages"][-1].text

    @tool(parse_docstring=True)
    def ask_policy_team(question: str) -> str:
        """Ask the policy specialist about returns, shipping, or warranty.

        Args:
            question: A self-contained question about store policy.
        """
        result = policy_agent.invoke(
            {"messages": [{"role": "user", "content": question}]}
        )
        return result["messages"][-1].text

    # endregion

    # region supervisor
    return create_agent(
        model=model,
        tools=[ask_orders_team, ask_policy_team],
        system_prompt="You are the Northwind Gadgets support lead. "
        "Delegate to your specialists, then combine their answers into one "
        "short, friendly reply. Never invent facts they did not give.",
        name="supervisor",
    )
    # endregion


# region run
if __name__ == "__main__":
    load_dotenv()
    supervisor = build_team()
    question = (
        "My ORD-1001 headphones are late. Is that covered by your delivery "
        "guarantee, and can I return them when they arrive?"
    )
    result = supervisor.invoke(
        {"messages": [{"role": "user", "content": question}]},
        config={"recursion_limit": 12},
    )
    for message in result["messages"]:
        for call in getattr(message, "tool_calls", []):
            print(
                f"supervisor -> {call['name']}: {call['args']['question']}"
            )
    print("\nFinal answer:", result["messages"][-1].text)
# endregion
