"""Offline tests for Project 1. No API key, no network."""

import sqlite3
from datetime import date

import pytest
from langchain.messages import AIMessage
from langchain_core.language_models.fake_chat_models import (
    GenericFakeChatModel,
)
from support_agent import build_agent
from support_data import create_database
from support_tools import Customer, return_eligibility

TODAY = date(2026, 11, 27)


def delivered(days_ago: int, item="charger", opened=0) -> dict:
    return {
        "status": "delivered",
        "delivered_on": date.fromordinal(
            TODAY.toordinal() - days_ago
        ).isoformat(),
        "item_type": item,
        "opened": opened,
    }


# region rule_tests
@pytest.mark.parametrize(
    ("order", "faulty", "eligible"),
    [
        (delivered(12), False, True),  # Inside the window.
        (delivered(30), False, True),  # Last day still counts.
        (delivered(31), False, False),  # Window closed.
        # Opened earbuds: refused for hygiene, unless they're faulty.
        (delivered(5, "earbuds", opened=1), False, False),
        (delivered(5, "earbuds", opened=1), True, True),
        ({"status": "in_transit"}, False, False),  # Not delivered yet.
    ],
)
def test_return_rule(order, faulty, eligible):
    assert return_eligibility(order, TODAY, faulty)["eligible"] is eligible


def test_faulty_after_window_points_to_warranty():
    result = return_eligibility(delivered(42), TODAY, faulty=True)
    assert result["warranty_claim"] is True


def test_change_of_mind_return_costs_the_fee():
    result = return_eligibility(delivered(3), TODAY, faulty=False)
    assert result["return_shipping_fee"] == 6.0


# endregion


# region agent_tests
class FakeToolModel(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


class NoStore:
    def similarity_search(self, query, k=3):
        return []


def run(tmp_path, *script, customer="C-100"):
    db = create_database(tmp_path / "s.db", today=TODAY)
    agent = build_agent(
        FakeToolModel(messages=iter(script)),
        NoStore(),
        db,
        today=lambda: TODAY,
    )
    result = agent.invoke(
        {"messages": [{"role": "user", "content": "hi"}]},
        context=Customer(customer_id=customer),
    )
    return db, result


def call(name, args, call_id="c1"):
    return AIMessage(
        content="", tool_calls=[{"name": name, "args": args, "id": call_id}]
    )


def final(answer, escalated=False):
    args = {"answer": answer, "citations": [], "escalated": escalated}
    return call("SupportAnswer", args, "final")


def test_customer_cannot_check_someone_elses_order(tmp_path):
    _, result = run(
        tmp_path,
        call("check_return_eligibility",
             {"order_id": "ORD-1003", "item_is_faulty": False}),
        final("No such order."),
    )  # fmt: skip
    tool_reply = [m for m in result["messages"] if m.type == "tool"][0]
    assert "No order ORD-1003" in tool_reply.text


def test_escalation_creates_a_ticket(tmp_path):
    db, result = run(
        tmp_path,
        call("escalate_to_human",
             {"reason": "Wants a refund", "order_id": "ORD-1004"}),
        final("A person will contact you.", escalated=True),
    )  # fmt: skip
    with sqlite3.connect(db) as conn:
        tickets = conn.execute(
            "SELECT customer_id, order_id FROM tickets"
        ).fetchall()
    assert tickets == [("C-100", "ORD-1004")]
    assert result["structured_response"].escalated is True


# endregion
