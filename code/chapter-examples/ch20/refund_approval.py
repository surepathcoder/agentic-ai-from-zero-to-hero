"""Chapter 20 - A refund that waits for a manager's approval.

Runs offline (no LLM) so you can focus on pausing and resuming.
    uv run python refund_approval.py
"""

from typing import Literal, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

ORDER_TOTALS = {"ORD-1001": 149.00, "ORD-1002": 39.00}
REFUNDS_ISSUED: list[dict] = []  # Stands in for a payment system.


class RefundState(TypedDict):
    order_id: str
    reason: str
    amount: float
    status: str


# region nodes
def propose_refund(state: RefundState) -> dict:
    amount = ORDER_TOTALS[state["order_id"]]
    return {"amount": amount, "status": "awaiting approval"}


def manager_approval(
    state: RefundState,
) -> Command[Literal["issue_refund", "notify_rejected"]]:
    # Pause the graph here. The dict is shown to the human reviewer.
    decision = interrupt(
        {
            "question": "Approve this refund?",
            "order_id": state["order_id"],
            "amount": state["amount"],
            "reason": state["reason"],
        }
    )
    # When resumed, interrupt() returns the human's answer.
    if decision["action"] == "approve":
        return Command(goto="issue_refund")
    if decision["action"] == "edit":
        return Command(
            update={"amount": float(decision["amount"])},
            goto="issue_refund",
        )
    return Command(update={"status": "rejected"}, goto="notify_rejected")


def issue_refund(state: RefundState) -> dict:
    # The irreversible action happens only AFTER approval, in its own
    # node, so it never runs twice when the graph resumes.
    REFUNDS_ISSUED.append(
        {"order": state["order_id"], "usd": state["amount"]}
    )
    return {"status": f"refunded ${state['amount']:.2f}"}


def notify_rejected(state: RefundState) -> dict:
    return {"status": "rejected; customer will be told why"}


# endregion


# region graph
def build_graph():
    builder = StateGraph(RefundState)
    builder.add_node("propose_refund", propose_refund)
    builder.add_node("manager_approval", manager_approval)
    builder.add_node("issue_refund", issue_refund)
    builder.add_node("notify_rejected", notify_rejected)
    builder.add_edge(START, "propose_refund")
    builder.add_edge("propose_refund", "manager_approval")
    builder.add_edge("issue_refund", END)
    builder.add_edge("notify_rejected", END)
    # Interrupts need a checkpointer: the paused state must be saved.
    return builder.compile(checkpointer=InMemorySaver())


# endregion


# region run
def run(thread_id: str, order_id: str, reason: str, decision: dict) -> None:
    graph = build_graph()
    config = {"configurable": {"thread_id": thread_id}}

    # 1. Start. The graph runs until it reaches interrupt(), then stops.
    result = graph.invoke(
        {"order_id": order_id, "reason": reason, "status": "new"}, config
    )
    pending = result["__interrupt__"][0].value
    print(f"PAUSED, waiting for a human: {pending}")
    print(
        f"  state saved: status={graph.get_state(config).values['status']}"
    )

    # 2. Later (seconds or days), a manager decides. Resume the thread.
    result = graph.invoke(Command(resume=decision), config)
    print(f"  manager said {decision} -> {result['status']}\n")


if __name__ == "__main__":
    run("t1", "ORD-1002", "Charger arrived broken", {"action": "approve"})
    run("t2", "ORD-1001", "Late delivery", {"action": "edit", "amount": 20})
    run("t3", "ORD-1001", "Changed my mind", {"action": "reject"})
    print("Refunds actually issued:", REFUNDS_ISSUED)
# endregion
