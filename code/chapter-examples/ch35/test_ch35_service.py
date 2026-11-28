"""Offline tests for the production service. No API keys, no Docker.

A tiny in-memory stand-in replaces Redis, and a fake model replaces
the LLM, so we can test auth, rate limits, isolation, and jobs.
"""

import app_prod
from fastapi.testclient import TestClient
from langchain.messages import AIMessage
from langchain_core.language_models.fake_chat_models import (
    GenericFakeChatModel,
)
from langgraph.checkpoint.memory import InMemorySaver


# region fakes
class FakeRedis:
    """Just the few Redis commands the service uses."""

    def __init__(self):
        self.data: dict = {}

    async def incr(self, key):
        self.data[key] = self.data.get(key, 0) + 1
        return self.data[key]

    async def expire(self, key, seconds):
        return True

    async def hset(self, key, mapping):
        self.data.setdefault(key, {}).update(mapping)

    async def hgetall(self, key):
        return dict(self.data.get(key, {}))


class FakeToolModel(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


KEYS = {"key-alex": "C-100", "key-sam": "C-200"}


def make_client(*answers) -> TestClient:
    model = FakeToolModel(messages=iter(answers))
    agent = app_prod.build_agent(model, InMemorySaver())
    summarizer = FakeToolModel(messages=iter([AIMessage("A summary.")]))
    app = app_prod.create_app(
        agent=agent, redis=FakeRedis(), summarizer=summarizer, api_keys=KEYS
    )
    return TestClient(app)


def chat(client, key, message="hi", thread="t1"):
    return client.post(
        "/chat",
        json={"message": message, "thread_id": thread},
        headers={"X-API-Key": key},
    )


# endregion


# region tests
def test_missing_or_wrong_key_is_refused():
    with make_client() as client:
        assert (
            client.post(
                "/chat", json={"message": "hi", "thread_id": "t"}
            ).status_code
            == 401
        )
        assert chat(client, "wrong-key").status_code == 401


def test_rate_limit_returns_429():
    answers = [AIMessage(f"answer {i}") for i in range(20)]
    with make_client(*answers) as client:
        codes = [chat(client, "key-alex").status_code for _ in range(11)]
    assert codes[:10] == [200] * 10
    assert codes[10] == 429


def test_customers_cannot_read_each_others_threads():
    with make_client(
        AIMessage("Hello Alex"), AIMessage("Hello Sam")
    ) as client:
        chat(client, "key-alex", "I'm Alex", thread="shared-name")
        chat(client, "key-sam", "I'm Sam", thread="shared-name")
        agent = client.app.state.agent
        alex = agent.get_state(
            app_prod.thread_config("C-100", "shared-name")
        )
        sam = agent.get_state(
            app_prod.thread_config("C-200", "shared-name")
        )
    assert len(alex.values["messages"]) == 2  # Two separate threads.
    assert len(sam.values["messages"]) == 2


def test_background_job_runs_and_only_its_owner_can_read_it():
    with make_client(AIMessage("Hi!")) as client:
        chat(client, "key-alex")
        start = client.post(
            "/jobs/summary",
            json={"thread_id": "t1"},
            headers={"X-API-Key": "key-alex"},
        )
        job_id = start.json()["job_id"]
        own = client.get(
            f"/jobs/{job_id}", headers={"X-API-Key": "key-alex"}
        )
        other = client.get(
            f"/jobs/{job_id}", headers={"X-API-Key": "key-sam"}
        )
    assert start.status_code == 202
    assert own.json()["status"] == "done"
    assert own.json()["result"] == "A summary."
    assert other.status_code == 404  # Sam can't see Alex's job.


# endregion
