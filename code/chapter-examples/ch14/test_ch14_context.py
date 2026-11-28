"""Offline tests for Chapter 14. No API key needed."""

from context_agent import CustomerContext, build_agent
from langchain.messages import AIMessage
from langchain_core.language_models.fake_chat_models import (
    GenericFakeChatModel,
)


class FakeToolModel(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def ask_as(customer_id: str, order_id: str) -> str:
    """Script the model to request one order, and return the tool result."""
    model = FakeToolModel(
        messages=iter(
            [
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "get_my_order",
                            "args": {"order_id": order_id},
                            "id": "call_1",
                        }
                    ],
                ),
                AIMessage(content="Done."),
            ]
        )
    )
    result = build_agent(model).invoke(
        {"messages": [{"role": "user", "content": "status?"}]},
        context=CustomerContext(customer_id=customer_id),
    )
    return result["messages"][2].text  # The ToolMessage.


# region tests
def test_customer_can_see_own_order():
    assert "in_transit" in ask_as("C-100", "ORD-1001")


def test_customer_cannot_see_someone_elses_order():
    result = ask_as("C-100", "ORD-1003")  # ORD-1003 belongs to C-200.
    assert "error" in result
    assert "Lumi" not in result  # Nothing about the order leaks.


# endregion
