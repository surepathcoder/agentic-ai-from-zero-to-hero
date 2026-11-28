"""Offline test for the token budget guardrail. No API key needed."""

from budget import enforce_token_budget
from langchain.agents import create_agent
from langchain.messages import AIMessage
from langchain_core.language_models.fake_chat_models import (
    GenericFakeChatModel,
)


class FakeToolModel(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def noop() -> str:
    """Does nothing."""
    return "ok"


# region test
def test_budget_stops_the_run_after_an_expensive_call():
    expensive = AIMessage(
        content="",
        tool_calls=[{"name": "noop", "args": {}, "id": "c1"}],
        usage_metadata={
            "input_tokens": 3500,
            "output_tokens": 10,
            "total_tokens": 3510,
        },
    )
    model = FakeToolModel(messages=iter([expensive, AIMessage("never")]))
    agent = create_agent(
        model, tools=[noop], middleware=[enforce_token_budget]
    )
    result = agent.invoke({"messages": [{"role": "user", "content": "hi"}]})
    assert result["messages"][-1].text.startswith("Sorry, this request")


# endregion
