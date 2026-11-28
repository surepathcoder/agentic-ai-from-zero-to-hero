"""Offline tests for agent_with_memory.py. No API key or network needed."""

import agent_with_memory as awm
import pytest
from google.genai import errors, types


def user(text):
    return types.Content(role="user", parts=[types.Part(text=text)])


def model(text):
    return types.Content(role="model", parts=[types.Part(text=text)])


def tool_result(name):
    return types.Content(
        role="user",
        parts=[
            types.Part.from_function_response(
                name=name, response={"ok": True}
            )
        ],
    )


def text_response(text):
    return types.GenerateContentResponse(
        candidates=[types.Candidate(content=model(text))]
    )


@pytest.fixture(autouse=True)
def temp_memory_file(tmp_path, monkeypatch):
    # Never touch the real memory.json during tests, and don't really sleep.
    monkeypatch.setattr(awm, "MEMORY_FILE", tmp_path / "memory.json")
    monkeypatch.setattr(awm.time, "sleep", lambda seconds: None)


# region trim_test
def test_trim_keeps_recent_turns_and_never_splits_tool_results():
    history = [
        user("q1"),
        model("a1"),
        user("q2"),
        model("call"),
        tool_result("t"),
        model("a2"),
        user("q3"),
        model("a3"),
    ]
    trimmed = awm.trim_history(history, max_turns=2)
    assert trimmed[0].parts[0].text == "q2"  # Starts at a user turn.
    assert len(trimmed) == 6  # q2's tool call and result kept together.


# endregion


def test_tool_results_are_not_counted_as_user_turns():
    assert awm.is_user_text(user("hello"))
    assert not awm.is_user_text(tool_result("t"))


def test_remember_fact_persists_and_skips_duplicates():
    awm.remember_fact("Name is Alex")
    awm.remember_fact("Name is Alex")
    assert awm.load_memories() == ["Name is Alex"]


def test_remember_fact_rejects_huge_input():
    assert "error" in awm.remember_fact("x" * 500)


# region retry_tests
class FlakyClient:
    """Fails with the given error codes first, then succeeds."""

    def __init__(self, codes):
        self.codes = list(codes)
        self.calls = 0
        self.models = self

    def generate_content(self, **kwargs):
        self.calls += 1
        if self.codes:
            raise errors.APIError(
                self.codes.pop(0), {"error": {"message": "fail"}}
            )
        return text_response("ok")


def test_temporary_errors_are_retried():
    client = FlakyClient([503, 429])
    assert (
        awm.generate_with_retry(client, model="m", contents=[]).text == "ok"
    )
    assert client.calls == 3


def test_permanent_errors_are_not_retried():
    client = FlakyClient([400])
    with pytest.raises(errors.APIError):
        awm.generate_with_retry(client, model="m", contents=[])
    assert client.calls == 1


# endregion


def test_agent_remembers_earlier_turns():
    client = FlakyClient([])
    agent = awm.SupportAgent(client, verbose=False)
    agent.ask("My name is Alex.")
    agent.ask("What's my name?")
    # Second turn sends: q1, a1, q2.
    assert len(agent.history) == 4
