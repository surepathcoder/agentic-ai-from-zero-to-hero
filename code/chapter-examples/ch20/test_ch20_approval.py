"""Offline tests for Chapter 20. No API key needed."""

import hitl_agent
import refund_approval
from langchain.messages import AIMessage
from langchain_core.language_models.fake_chat_models import (
    GenericFakeChatModel,
)
from langgraph.types import Command


class FakeToolModel(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


# region graph_tests
def start(graph, thread_id):
    config = {"configurable": {"thread_id": thread_id}}
    result = graph.invoke(
        {"order_id": "ORD-1001", "reason": "late", "status": "new"}, config
    )
    return config, result


def test_nothing_is_refunded_while_waiting():
    refund_approval.REFUNDS_ISSUED.clear()
    graph = refund_approval.build_graph()
    config, result = start(graph, "a")
    assert "__interrupt__" in result
    assert graph.get_state(config).next == ("manager_approval",)
    assert refund_approval.REFUNDS_ISSUED == []  # Paused, not paid.


def test_edit_changes_the_amount():
    refund_approval.REFUNDS_ISSUED.clear()
    graph = refund_approval.build_graph()
    config, _ = start(graph, "b")
    graph.invoke(Command(resume={"action": "edit", "amount": 20}), config)
    assert refund_approval.REFUNDS_ISSUED == [
        {"order": "ORD-1001", "usd": 20.0}
    ]


def test_reject_issues_no_refund():
    refund_approval.REFUNDS_ISSUED.clear()
    graph = refund_approval.build_graph()
    config, _ = start(graph, "c")
    result = graph.invoke(Command(resume={"action": "reject"}), config)
    assert result["status"].startswith("rejected")
    assert refund_approval.REFUNDS_ISSUED == []


# endregion


def test_agent_refund_rejected_by_manager_never_runs():
    hitl_agent.ISSUED.clear()
    refund_call = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "issue_refund",
                "args": {"order_id": "ORD-1002", "amount": 39.0},
                "id": "c1",
            }
        ],
    )
    model = FakeToolModel(
        messages=iter([refund_call, AIMessage("A manager declined it.")])
    )
    agent = hitl_agent.build_agent(model)
    config = {"configurable": {"thread_id": "t"}}
    agent.invoke(
        {"messages": [{"role": "user", "content": "refund"}]}, config
    )
    decision = {"type": "reject", "message": "Not eligible."}
    agent.invoke(Command(resume={"decisions": [decision]}), config)
    assert hitl_agent.ISSUED == []
