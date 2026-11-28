"""Offline tests for the create_agent version. No API key needed."""

import pytest
from langchain.messages import AIMessage
from langchain_agent import build_agent
from langchain_core.language_models.fake_chat_models import (
    GenericFakeChatModel,
)
from langgraph.errors import GraphRecursionError


# region fake
class FakeToolModel(GenericFakeChatModel):
    """A scripted chat model. create_agent calls bind_tools(), so we
    accept the tools and simply return the same fake model."""

    def bind_tools(self, tools, **kwargs):
        return self


def call(name, args, call_id="call_1"):
    return AIMessage(
        content="", tool_calls=[{"name": name, "args": args, "id": call_id}]
    )


# endregion


# region tests
def test_agent_runs_tool_and_answers():
    model = FakeToolModel(
        messages=iter(
            [
                call("get_order_status", {"order_id": "ORD-1001"}),
                AIMessage(content="It's in transit."),
            ]
        )
    )
    result = build_agent(model).invoke(
        {"messages": [{"role": "user", "content": "Where is ORD-1001?"}]}
    )
    kinds = [type(m).__name__ for m in result["messages"]]
    assert kinds == [
        "HumanMessage",
        "AIMessage",
        "ToolMessage",
        "AIMessage",
    ]
    assert "in_transit" in result["messages"][2].content
    assert result["messages"][-1].text == "It's in transit."


def test_invalid_arguments_are_sent_back_to_the_model():
    model = FakeToolModel(
        messages=iter(
            [
                call("get_order_status", {"wrong_name": "ORD-1001"}),
                AIMessage(content="Let me try again."),
            ]
        )
    )
    result = build_agent(model).invoke(
        {"messages": [{"role": "user", "content": "Where is ORD-1001?"}]}
    )
    assert "Field required" in result["messages"][2].content


def test_recursion_limit_stops_an_endless_loop():
    # A fresh message with a unique id each time. Reusing one message
    # object would make LangGraph treat it as the same message.
    endless = (
        call("search_policies", {"topic": "returns"}, f"call_{i}")
        for i in range(50)
    )
    agent = build_agent(FakeToolModel(messages=endless))
    with pytest.raises(GraphRecursionError):
        agent.invoke(
            {"messages": [{"role": "user", "content": "loop"}]},
            config={"recursion_limit": 6},
        )


# endregion
