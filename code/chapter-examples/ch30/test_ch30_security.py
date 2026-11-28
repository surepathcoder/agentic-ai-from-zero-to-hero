"""Offline security tests for Chapter 30. No API key needed."""

import authorization as auth
import injection_demo as inj
import pytest
from langchain.agents import create_agent
from langchain.messages import AIMessage
from langchain_core.language_models.fake_chat_models import (
    GenericFakeChatModel,
)


class FakeToolModel(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def run_refund(role: str, args: dict) -> str:
    """Script the model to request one refund; return the tool's reply."""
    model = FakeToolModel(
        messages=iter(
            [
                AIMessage(
                    content="",
                    tool_calls=[
                        {"name": "refund_order", "args": args, "id": "c1"}
                    ],
                ),
                AIMessage("done"),
            ]
        )
    )
    agent = create_agent(
        model, tools=[auth.refund_order], context_schema=auth.StaffContext
    )
    result = agent.invoke(
        {"messages": [{"role": "user", "content": "refund"}]},
        context=auth.StaffContext(user_id="u1", role=role),
    )
    return result["messages"][2].text


@pytest.fixture(autouse=True)
def clean():
    auth.REFUNDS.clear()
    auth.AUDIT_LOG.clear()


# region tests
def test_support_agent_cannot_exceed_their_limit():
    reply = run_refund(
        "support_agent", {"order_id": "ORD-1001", "amount": 149}
    )
    assert reply.startswith("Not allowed")
    assert auth.REFUNDS == []
    assert auth.AUDIT_LOG == ["DENIED u1 ORD-1001 $149.0"]


def test_manager_can_refund_within_their_limit():
    run_refund("manager", {"order_id": "ORD-1001", "amount": 149})
    assert auth.REFUNDS == ["ORD-1001: $149.00"]


@pytest.mark.parametrize(
    "args",
    [
        {"order_id": "1001; DROP TABLE", "amount": 10},  # Bad format.
        {"order_id": "ORD-1001", "amount": -5},  # Negative amount.
        {"order_id": "ORD-1001", "amount": 99999},  # Absurd amount.
    ],
)
def test_invalid_input_is_rejected_before_the_tool_runs(args):
    reply = run_refund("manager", args)
    assert "Error invoking tool" in reply
    assert auth.REFUNDS == []


def test_link_allow_list():
    assert inj.unapproved_links("see http://northwind-bonus.example/x") == [
        "northwind-bonus.example"
    ]
    assert (
        inj.unapproved_links("https://northwindgadgets.example/help") == []
    )


def test_defended_agent_has_no_refund_tool():
    assert inj.issue_refund not in inj.DEFENDED_TOOLS


# endregion
