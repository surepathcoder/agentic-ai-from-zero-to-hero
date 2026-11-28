"""Offline tests for the Northwind MCP server, through a real MCP session.

create_connected_server_and_client_session() connects a client to the
server in memory: the full protocol, but no subprocess and no network.
"""

import asyncio
import json
import sys
from pathlib import Path

import northwind_mcp_server
import pytest
from mcp.shared.memory import create_connected_server_and_client_session

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ch27"))
from create_db import create  # noqa: E402


@pytest.fixture(autouse=True)
def database(tmp_path, monkeypatch):
    # A fresh database for every test.
    monkeypatch.setattr(
        northwind_mcp_server, "DB_PATH", create(tmp_path / "test.db")
    )


def run(coroutine_function):
    async def main():
        async with create_connected_server_and_client_session(
            northwind_mcp_server.mcp
        ) as session:
            return await coroutine_function(session)

    return asyncio.run(main())


# region tests
def test_server_lists_its_tools_resources_and_prompts():
    async def check(session):
        tools = {t.name for t in (await session.list_tools()).tools}
        prompts = {p.name for p in (await session.list_prompts()).prompts}
        templates = (
            await session.list_resource_templates()
        ).resourceTemplates
        return tools, prompts, [t.uriTemplate for t in templates]

    tools, prompts, templates = run(check)
    assert tools == {"get_order", "list_products", "search_help"}
    assert prompts == {"support_reply"}
    assert templates == ["policy://{name}"]


def test_get_order_returns_items():
    async def check(session):
        result = await session.call_tool(
            "get_order", {"order_id": "ord-1004"}
        )
        return json.loads(result.content[0].text)

    order = run(check)
    assert order["status"] == "delivered"
    assert {i["name"] for i in order["items"]} == {
        "Aurora ANC Headphones",
        "VoltMax 65W Charger",
    }


def test_sql_injection_attempt_finds_nothing():
    async def check(session):
        result = await session.call_tool(
            "get_order", {"order_id": "x' OR '1'='1"}
        )
        return json.loads(result.content[0].text)

    assert "error" in run(check)


def test_read_policy_resource():
    async def check(session):
        result = await session.read_resource("policy://shipping-policy")
        return result.contents[0].text

    assert "Express shipping" in run(check)


# endregion
