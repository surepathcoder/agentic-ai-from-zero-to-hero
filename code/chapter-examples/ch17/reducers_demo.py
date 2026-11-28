"""Chapter 17 - How state updates merge. Runs offline: no API key."""

import operator
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph


# region state
class State(TypedDict):
    status: str  # No reducer: a new value replaces the old one.
    log: Annotated[list[str], operator.add]  # Reducer: lists are added.


# endregion


# region nodes
def receive(state: State) -> dict:
    # A node returns only the keys it wants to change.
    return {"status": "received", "log": ["receive ran"]}


def process(state: State) -> dict:
    return {"status": "processed", "log": ["process ran"]}


# endregion

# region graph
builder = StateGraph(State)
builder.add_node("receive", receive)
builder.add_node("process", process)
builder.add_edge(START, "receive")
builder.add_edge("receive", "process")
builder.add_edge("process", END)
graph = builder.compile()

result = graph.invoke({"status": "new", "log": ["created"]})
print(result)
# endregion

# region mermaid
# LangGraph can draw its own diagram as Mermaid text.
print(graph.get_graph().draw_mermaid())
# endregion
