"""Offline tests for Chapter 18. No API key needed."""

import pytest
from agent_graph import build_graph
from langchain.messages import AIMessage
from langchain_core.language_models.fake_chat_models import (
    GenericFakeChatModel,
)
from langgraph.errors import GraphRecursionError
from routing_graph import route_by_category


class FakeToolModel(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def tool_call(name, args, call_id):
    return AIMessage(
        content="", tool_calls=[{"name": name, "args": args, "id": call_id}]
    )


# region tests
@pytest.mark.parametrize(
    ("category", "expected"),
    [
        ("shipping", "shipping_specialist"),
        ("returns", "returns_specialist"),
        ("other", "human_queue"),
    ],
)
def test_router_picks_the_right_node(category, expected):
    # Routing functions are plain Python: test them directly.
    state = {"message": "", "category": category, "reply": ""}
    assert route_by_category(state) == expected


def test_agent_graph_loops_through_tools():
    model = FakeToolModel(
        messages=iter(
            [
                tool_call(
                    "get_order_status", {"order_id": "ORD-1001"}, "c1"
                ),
                AIMessage(content="It is in transit."),
            ]
        )
    )
    result = build_graph(model).invoke(
        {"messages": [{"role": "user", "content": "Where is ORD-1001?"}]}
    )
    kinds = [m.type for m in result["messages"]]
    assert kinds == ["human", "ai", "tool", "ai"]


def test_recursion_limit_stops_the_loop():
    endless = (
        tool_call("search_policies", {"topic": "returns"}, f"c{i}")
        for i in range(50)
    )
    graph = build_graph(FakeToolModel(messages=endless))
    with pytest.raises(GraphRecursionError):
        graph.invoke(
            {"messages": [{"role": "user", "content": "loop"}]},
            config={"recursion_limit": 5},
        )


# endregion
