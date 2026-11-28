"""Chapter 18 - The agent loop, built by hand as a LangGraph graph."""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain.messages import SystemMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ch12"))
from northwind_tools import TOOLS  # noqa: E402

SYSTEM = SystemMessage(
    "You are the Northwind Gadgets support agent. Use tools for facts. "
    "Be brief."
)


# region build
def build_graph(model, checkpointer=None, store=None):
    model_with_tools = model.bind_tools(TOOLS)

    def call_model(state: MessagesState) -> dict:
        # The system message is added here, not stored in the state.
        reply = model_with_tools.invoke([SYSTEM, *state["messages"]])
        return {"messages": [reply]}

    def should_continue(state: MessagesState) -> str:
        last = state["messages"][-1]
        return "tools" if last.tool_calls else END

    builder = StateGraph(MessagesState)
    builder.add_node("model", call_model)
    # ToolNode runs every tool call in the last AI message.
    builder.add_node("tools", ToolNode(TOOLS))
    builder.add_edge(START, "model")
    builder.add_conditional_edges("model", should_continue, ["tools", END])
    builder.add_edge("tools", "model")  # The loop!
    # Chapter 19 passes a checkpointer and a store. They're optional.
    return builder.compile(checkpointer=checkpointer, store=store)


# endregion

# region run
if __name__ == "__main__":
    load_dotenv()
    graph = build_graph(init_chat_model(os.environ["MODEL"]))
    result = graph.invoke(
        {"messages": [{"role": "user", "content": "Is ORD-1001 late?"}]},
        config={"recursion_limit": 10},  # Always set a limit.
    )
    for message in result["messages"]:
        calls = [
            call["name"] for call in getattr(message, "tool_calls", [])
        ]
        print(f"{message.type}: {message.text[:60] or calls}")
# endregion
