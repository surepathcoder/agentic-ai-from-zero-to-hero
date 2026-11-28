"""Offline tests for Chapter 37's observability. No API key needed."""

import json
import logging
import sys
from pathlib import Path

from fastapi.testclient import TestClient
from langchain.messages import AIMessage
from langchain_core.language_models.fake_chat_models import (
    GenericFakeChatModel,
)
from observability import JsonFormatter, instrument

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ch34"))
from app import build_agent, create_app  # noqa: E402


class FakeToolModel(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def client() -> TestClient:
    agent = build_agent(FakeToolModel(messages=iter([AIMessage("Hi!")])))
    return TestClient(instrument(create_app(agent)))


# region tests
def test_request_id_is_returned_and_reused():
    with client() as c:
        fresh = c.get("/health")
        given = c.get("/health", headers={"X-Request-ID": "abc123"})
    assert len(fresh.headers["X-Request-ID"]) == 32
    assert given.headers["X-Request-ID"] == "abc123"


def test_metrics_count_requests_by_path_and_status():
    with client() as c:
        c.get("/health")
        c.post("/chat", json={"message": "hi", "thread_id": "t1"})
        c.post("/chat", json={"message": "", "thread_id": "t1"})  # 422
        text = c.get("/metrics").text
    assert 'http_requests_total{path="/health",status="200"} 1' in text
    assert 'http_requests_total{path="/chat",status="200"} 1' in text
    assert 'http_requests_total{path="/chat",status="422"} 1' in text


def test_log_lines_are_json():
    record = logging.LogRecord(
        "n", logging.INFO, "f", 1, "request", (), None
    )
    record.fields = {"path": "/chat", "status": 200}
    line = json.loads(JsonFormatter().format(record))
    assert line["message"] == "request" and line["status"] == 200


# endregion
