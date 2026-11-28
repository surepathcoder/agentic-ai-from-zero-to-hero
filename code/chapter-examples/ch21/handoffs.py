"""Chapter 21 - Handoffs: one agent passes the conversation to another."""

import os
import sys
from pathlib import Path
from typing import NotRequired

from dotenv import load_dotenv
from langchain.agents import AgentState, create_agent
from langchain.messages import AIMessage, ToolMessage
from langchain.tools import ToolRuntime, tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ch12"))
from northwind_tools import get_order_status, search_policies  # noqa: E402


# region state
class SupportState(AgentState):
    # Which agent is currently talking to the customer.
    active_agent: NotRequired[str]


# endregion


# region transfer
def make_transfer_tool(target: str, description: str):
    @tool(f"transfer_to_{target}", description=description)
    def transfer(runtime: ToolRuntime) -> Command:
        # Keep the AI message that asked for the transfer, plus a tool
        # result for it, so the history stays valid for the next agent.
        last_ai = next(
            m
            for m in reversed(runtime.state["messages"])
            if isinstance(m, AIMessage)
        )
        done = ToolMessage(
            content=f"Transferred to {target}.",
            tool_call_id=runtime.tool_call_id,
        )
        return Command(
            goto=target,  # The node to run next...
            update={"active_agent": target, "messages": [last_ai, done]},
            graph=Command.PARENT,  # ...in the PARENT graph, not this agent.
        )

    return transfer


# endregion


# region build
def build_graph(model=None):
    model = model or os.environ["MODEL"]
    orders_agent = create_agent(
        model=model,
        tools=[
            get_order_status,
            make_transfer_tool(
                "returns_agent",
                "Transfer the customer to the returns team.",
            ),
        ],
        system_prompt="You are the orders agent. Help with order status. "
        "For anything about returns or refunds, transfer to the returns "
        "team. Be brief.",
    )
    returns_agent = create_agent(
        model=model,
        tools=[
            search_policies,
            make_transfer_tool(
                "orders_agent", "Transfer the customer to the orders team."
            ),
        ],
        system_prompt="You are the returns agent. Explain the returns "
        "policy using the tool. For order status, transfer to the orders "
        "team. Be brief.",
    )

    def route_start(state: SupportState) -> str:
        # New turns go to whichever agent was last active.
        return state.get("active_agent", "orders_agent")

    def route_after(state: SupportState) -> str:
        # If the agent finished with a plain answer, the turn is over.
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and not last.tool_calls:
            return END
        return state.get("active_agent", "orders_agent")

    builder = StateGraph(SupportState)
    builder.add_node("orders_agent", orders_agent)
    builder.add_node("returns_agent", returns_agent)
    builder.add_conditional_edges(
        START, route_start, ["orders_agent", "returns_agent"]
    )
    for name in ["orders_agent", "returns_agent"]:
        builder.add_conditional_edges(
            name, route_after, ["orders_agent", "returns_agent", END]
        )
    return builder.compile(checkpointer=InMemorySaver())


# endregion

# region run
if __name__ == "__main__":
    load_dotenv()
    graph = build_graph()
    config = {"configurable": {"thread_id": "c1"}, "recursion_limit": 20}
    for text in [
        "Where is ORD-1002?",
        "Great. It's a charger I don't need. Can I return it?",
    ]:
        result = graph.invoke(
            {"messages": [{"role": "user", "content": text}]}, config
        )
        print(f"USER: {text}")
        print(
            f"[{result.get('active_agent', 'orders_agent')}] "
            f"{result['messages'][-1].text}\n"
        )
# endregion
