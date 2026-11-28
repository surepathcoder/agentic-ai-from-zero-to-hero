"""Project 3 - The multi-agent business assistant.

A supervisor answers staff questions. It delegates data analysis to an
analyst subagent (read-only SQL), and uses the supplier's MCP tools.
Purchase orders need a manager's role AND a human approval, and every
tool call is written to the audit log.
"""

import asyncio
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from business_db import run_readonly_query
from langchain.agents import create_agent
from langchain.agents.middleware import (
    HumanInTheLoopMiddleware,
    ModelCallLimitMiddleware,
    wrap_tool_call,
)
from langchain.messages import ToolMessage
from langchain.tools import tool
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.checkpoint.memory import InMemorySaver

SENSITIVE = {"place_purchase_order"}
SUPPLIER_SERVER = Path(__file__).with_name("supplier_mcp_server.py")


# region context
@dataclass
class Staff:
    user_id: str
    role: Literal["viewer", "manager"]


# endregion


# region analyst
SCHEMA = """customers(id, name, country)      -- no email: not allowed
products(id, name, category, price_usd, stock)
orders(id, customer_id, order_date DATE, status)
order_items(order_id, product_id, quantity)"""


@tool
def run_sql(query: str) -> dict:
    """Run one read-only PostgreSQL SELECT query."""
    return run_readonly_query(query)


def build_analyst(model):
    return create_agent(
        model=model,
        tools=[run_sql],
        system_prompt="You are a data analyst for Northwind Gadgets. "
        f"Answer with SQL on this PostgreSQL schema:\n{SCHEMA}\n"
        "If a query fails, fix it. Reply with the numbers you found, "
        "briefly.",
        middleware=[ModelCallLimitMiddleware(run_limit=6)],
    )


def make_ask_analyst(analyst):
    @tool
    async def ask_analyst(question: str) -> str:
        """Ask the data analyst a self-contained question about sales,
        orders, customers, or stock levels."""
        result = await analyst.ainvoke(
            {"messages": [{"role": "user", "content": question}]},
            config={"recursion_limit": 14},
        )
        return result["messages"][-1].text

    return ask_analyst


# endregion


# region guards
def make_guards(audit_log):
    @wrap_tool_call
    async def audit_and_authorize(request, handler):
        staff = request.runtime.context
        call = request.tool_call

        async def log(outcome: str) -> None:
            # The audit write is ordinary (blocking) database code, so we
            # run it in a worker thread instead of blocking the event loop.
            await asyncio.to_thread(
                audit_log.record,
                staff.user_id, staff.role, call["name"], call["args"],
                outcome,
            )  # fmt: skip

        # Defense in depth: even if a viewer's agent somehow requested a
        # sensitive tool, refuse here, in code.
        if call["name"] in SENSITIVE and staff.role != "manager":
            await log("denied: role")
            return ToolMessage(
                content="Not allowed: only managers can do this.",
                tool_call_id=call["id"],
                status="error",
            )
        result = await handler(request)  # Run the real tool.
        await log("ok")
        return result

    return audit_and_authorize


# endregion


# region build
async def build_assistant(model, staff: Staff, audit_log, mcp_tools=None):
    """Build the supervisor for one staff member's role."""
    if mcp_tools is None:
        client = MultiServerMCPClient(
            {
                "supplier": {
                    "transport": "stdio",
                    "command": sys.executable,
                    "args": [str(SUPPLIER_SERVER)],
                }
            }
        )
        mcp_tools = await client.get_tools()
    # Least privilege: viewers never even see the purchase tool. We also
    # tell the model why, so it can explain instead of inventing a reason.
    role_note = "This user is a manager."
    if staff.role != "manager":
        mcp_tools = [t for t in mcp_tools if t.name not in SENSITIVE]
        role_note = (
            "This user is a viewer: they cannot place purchase orders. "
            "If asked, explain that ordering requires a manager."
        )

    return create_agent(
        model=model,
        tools=[make_ask_analyst(build_analyst(model)), *mcp_tools],
        system_prompt="You are the Northwind Gadgets business assistant "
        "for staff. Delegate data questions to the analyst. Use supplier "
        "tools for lead times and purchase orders. Only place a purchase "
        f"order when the user asks for one. {role_note} Be brief.",
        context_schema=Staff,
        middleware=[
            make_guards(audit_log),
            HumanInTheLoopMiddleware(
                interrupt_on={name: True for name in SENSITIVE}
            ),
            ModelCallLimitMiddleware(run_limit=10),
        ],
        checkpointer=InMemorySaver(),
    )


# endregion


def default_model():
    from langchain.chat_models import init_chat_model

    return init_chat_model(os.environ["MODEL"])
