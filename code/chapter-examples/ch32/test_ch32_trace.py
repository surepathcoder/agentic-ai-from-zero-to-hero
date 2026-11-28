"""Offline test for the trace recorder. No API key needed."""

import sys
from pathlib import Path

from langchain.messages import AIMessage
from langchain_core.language_models.fake_chat_models import (
    GenericFakeChatModel,
)
from trace_recorder import TraceRecorder

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ch13"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ch12"))
from langchain_agent import build_agent  # noqa: E402


class FakeToolModel(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


# region test
def test_recorder_sees_model_and_tool_calls():
    model = FakeToolModel(
        messages=iter(
            [
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "get_order_status",
                            "args": {"order_id": "ORD-1001"},
                            "id": "c1",
                        }
                    ],
                ),
                AIMessage(content="In transit."),
            ]
        )
    )
    recorder = TraceRecorder()
    build_agent(model).invoke(
        {"messages": [{"role": "user", "content": "Where is ORD-1001?"}]},
        config={"callbacks": [recorder]},
    )
    kinds = [(e["kind"], e["detail"]) for e in recorder.events]
    assert kinds == [
        ("model", "tool calls ['get_order_status']"),
        ("tool", "get_order_status"),
        ("model", "final answer"),
    ]


# endregion
