"""Chapter 18 - Command: update the state and choose the next node at once.

Runs offline: no API key needed.
"""

from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command


class OrderState(TypedDict):
    amount: float
    decision: str


# region command
def check_amount(
    state: OrderState,
) -> Command[Literal["auto_approve", "manager_review"]]:
    # One return value does two jobs: update state AND pick the next node.
    if state["amount"] <= 50:
        return Command(update={"decision": "small"}, goto="auto_approve")
    return Command(update={"decision": "large"}, goto="manager_review")


def auto_approve(state: OrderState) -> dict:
    return {"decision": state["decision"] + " -> approved automatically"}


def manager_review(state: OrderState) -> dict:
    return {"decision": state["decision"] + " -> sent to a manager"}


builder = StateGraph(OrderState)
builder.add_node("check_amount", check_amount)
builder.add_node("auto_approve", auto_approve)
builder.add_node("manager_review", manager_review)
builder.add_edge(START, "check_amount")
# No edges out of check_amount: its Command chooses the next node.
builder.add_edge("auto_approve", END)
builder.add_edge("manager_review", END)
graph = builder.compile()

print(graph.invoke({"amount": 25.0})["decision"])
print(graph.invoke({"amount": 400.0})["decision"])
# endregion
