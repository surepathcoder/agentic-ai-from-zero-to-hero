"""Offline tests for Project 3. No API key, no database, no network."""

import asyncio
import json

import supplier_mcp_server
from business_assistant import Staff, build_assistant, make_guards
from langchain.agents import create_agent
from langchain.messages import AIMessage
from langchain.tools import tool
from langchain_core.language_models.fake_chat_models import (
    GenericFakeChatModel,
)
from langgraph.types import Command
from mcp.shared.memory import create_connected_server_and_client_session


# region fakes
class FakeToolModel(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


class ListAuditLog:
    def __init__(self):
        self.rows = []

    def record(self, user_id, role, tool, args, outcome):
        self.rows.append((user_id, tool, outcome))


PLACED = []


@tool
def place_purchase_order(product_id: str, quantity: int) -> str:
    """Fake supplier tool."""
    PLACED.append((product_id, quantity))
    return "PO-TEST"


def order_call():
    return AIMessage(
        content="",
        tool_calls=[
            {
                "name": "place_purchase_order",
                "args": {"product_id": "P-3", "quantity": 20},
                "id": "c1",
            }
        ],
    )


# endregion


# region tests
def test_supplier_server_places_and_saves_orders(tmp_path, monkeypatch):
    monkeypatch.setattr(
        supplier_mcp_server, "ORDERS_FILE", tmp_path / "po.json"
    )

    async def check():
        async with create_connected_server_and_client_session(
            supplier_mcp_server.mcp
        ) as session:
            lead = await session.call_tool(
                "get_lead_time", {"product_id": "P-1"}
            )
            po = await session.call_tool(
                "place_purchase_order",
                {"product_id": "P-3", "quantity": 20},
            )
            return json.loads(lead.content[0].text), json.loads(
                po.content[0].text
            )

    lead, po = asyncio.run(check())
    assert lead["lead_days"] == 7
    assert po["po_number"] == "PO-0001"
    assert (
        json.loads((tmp_path / "po.json").read_text())[0]["quantity"] == 20
    )


def test_guard_denies_and_audits_a_viewer():
    PLACED.clear()
    audit = ListAuditLog()
    agent = create_agent(
        FakeToolModel(messages=iter([order_call(), AIMessage("No.")])),
        tools=[place_purchase_order],
        context_schema=Staff,
        middleware=[make_guards(audit)],
    )
    result = asyncio.run(
        agent.ainvoke(
            {"messages": [{"role": "user", "content": "order"}]},
            context=Staff(user_id="v1", role="viewer"),
        )
    )
    assert PLACED == []
    assert "only managers" in result["messages"][2].text
    assert audit.rows == [("v1", "place_purchase_order", "denied: role")]


def run_manager(decision):
    PLACED.clear()
    audit = ListAuditLog()
    model = FakeToolModel(messages=iter([order_call(), AIMessage("Done.")]))
    staff = Staff(user_id="m1", role="manager")

    async def flow():
        agent = await build_assistant(
            model, staff, audit, mcp_tools=[place_purchase_order]
        )
        config = {"configurable": {"thread_id": "t"}}
        first = await agent.ainvoke(
            {"messages": [{"role": "user", "content": "order"}]},
            config,
            context=staff,
        )
        assert "__interrupt__" in first  # Paused for approval.
        await agent.ainvoke(
            Command(resume={"decisions": [decision]}), config, context=staff
        )

    asyncio.run(flow())
    return audit


def test_rejected_order_never_runs():
    audit = run_manager({"type": "reject", "message": "No."})
    assert PLACED == []
    assert audit.rows == []


def test_approved_order_runs_and_is_audited():
    audit = run_manager({"type": "approve"})
    assert PLACED == [("P-3", 20)]
    assert audit.rows == [("m1", "place_purchase_order", "ok")]


# endregion
