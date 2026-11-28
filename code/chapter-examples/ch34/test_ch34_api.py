"""Offline API tests with FastAPI's TestClient and a fake model."""

from app import build_agent, create_app
from fastapi.testclient import TestClient
from langchain.messages import AIMessage
from langchain_core.language_models.fake_chat_models import (
    GenericFakeChatModel,
)


class FakeToolModel(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def client_with(*messages) -> TestClient:
    agent = build_agent(FakeToolModel(messages=iter(messages)))
    return TestClient(create_app(agent))


LOOKUP = AIMessage(
    content="",
    tool_calls=[
        {
            "name": "get_order_status",
            "args": {"order_id": "ORD-1001"},
            "id": "c1",
        }
    ],
)


# region tests
def test_chat_returns_answer_and_tools():
    with client_with(LOOKUP, AIMessage("It's in transit.")) as client:
        response = client.post(
            "/chat",
            json={"message": "Where is ORD-1001?", "thread_id": "t1"},
        )
    assert response.status_code == 200
    assert response.json() == {
        "thread_id": "t1",
        "answer": "It's in transit.",
        "tools_used": ["get_order_status"],
    }


def test_invalid_input_is_rejected_with_422():
    with client_with() as client:
        response = client.post(
            "/chat", json={"message": "", "thread_id": "bad id!"}
        )
    assert response.status_code == 422  # Validated before any LLM call.


def test_stream_sends_events():
    with client_with(LOOKUP, AIMessage("In transit.")) as client:
        response = client.post(
            "/chat/stream", json={"message": "Where?", "thread_id": "t2"}
        )
    assert "event: tool" in response.text
    assert 'data: {"name": "get_order_status"}' in response.text
    assert "event: answer" in response.text


def test_tools_used_counts_only_the_current_turn():
    turns = (LOOKUP, AIMessage("In transit."), AIMessage("ORD-1001."))
    with client_with(*turns) as client:
        body = {"message": "Where is ORD-1001?", "thread_id": "t3"}
        client.post("/chat", json=body)
        body["message"] = "Which order was that?"
        second = client.post("/chat", json=body).json()
    assert second["tools_used"] == []


# endregion
