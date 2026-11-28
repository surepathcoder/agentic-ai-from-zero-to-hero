"""Offline test for Chapter 21's handoff. No API key needed."""

from handoffs import build_graph
from langchain.messages import AIMessage
from langchain_core.language_models.fake_chat_models import (
    GenericFakeChatModel,
)


class FakeToolModel(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


# region test
def test_orders_agent_hands_off_to_returns_agent():
    # One scripted model shared by both agents, answering in turn.
    model = FakeToolModel(
        messages=iter(
            [
                # 1. The orders agent decides to transfer.
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "transfer_to_returns_agent",
                            "args": {},
                            "id": "t1",
                        }
                    ],
                ),
                # 2. The returns agent answers.
                AIMessage(content="You can return it within 30 days."),
            ]
        )
    )
    graph = build_graph(model)
    result = graph.invoke(
        {"messages": [{"role": "user", "content": "Can I return it?"}]},
        {"configurable": {"thread_id": "x"}, "recursion_limit": 10},
    )
    assert result["active_agent"] == "returns_agent"
    assert (
        result["messages"][-1].text == "You can return it within 30 days."
    )


# endregion
