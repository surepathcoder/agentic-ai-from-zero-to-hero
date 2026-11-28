"""Offline tests for mini_agent.py. No API key or network needed.

A fake client returns scripted model responses, so we can test the loop
itself: tool execution, error handling, and the step limit.
"""

import mini_agent
from google.genai import types


def text_response(text: str) -> types.GenerateContentResponse:
    return types.GenerateContentResponse(
        candidates=[
            types.Candidate(
                content=types.Content(
                    role="model", parts=[types.Part(text=text)]
                )
            )
        ]
    )


def call_response(name: str, args: dict) -> types.GenerateContentResponse:
    part = types.Part(
        function_call=types.FunctionCall(
            id=f"call_{name}", name=name, args=args
        )
    )
    return types.GenerateContentResponse(
        candidates=[
            types.Candidate(
                content=types.Content(role="model", parts=[part])
            )
        ]
    )


# region fake
class FakeClient:
    """Mimics client.models.generate_content with a list of responses."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []  # What the agent sent on each call.
        self.models = self

    def generate_content(self, *, model, contents, config):
        self.requests.append(list(contents))
        return self.responses.pop(0)


# endregion


def test_direct_answer_needs_one_call():
    client = FakeClient([text_response("Hello!")])
    assert mini_agent.run_agent("Hi", client, verbose=False) == "Hello!"
    assert len(client.requests) == 1


# region tool_test
def test_tool_result_is_sent_back_to_the_model():
    client = FakeClient(
        [
            call_response("get_order_status", {"order_id": "ORD-1001"}),
            text_response("Your order is in transit."),
        ]
    )
    answer = mini_agent.run_agent(
        "Where is ORD-1001?", client, verbose=False
    )
    assert answer == "Your order is in transit."
    # Second request = question, model's call, and the tool result.
    second = client.requests[1]
    result = second[-1].parts[0].function_response
    assert result.name == "get_order_status"
    assert (
        result.id == "call_get_order_status"
    )  # Result linked to its call.
    assert result.response["status"] == "in_transit"


# endregion


def test_unknown_tool_becomes_an_error_message():
    assert "error" in mini_agent.run_tool("delete_everything", {})


def test_bad_arguments_do_not_crash_the_agent():
    result = mini_agent.run_tool("get_order_status", {"wrong_name": "x"})
    assert result["error"].startswith("TypeError")


def test_missing_order_is_reported_not_invented():
    assert "error" in mini_agent.get_order_status("ORD-9999")


# region limit_test
def test_step_limit_stops_an_endless_loop():
    looping = [
        call_response("search_policies", {"topic": "returns"})
    ] * mini_agent.MAX_STEPS
    client = FakeClient(looping)
    answer = mini_agent.run_agent("Loop forever", client, verbose=False)
    assert answer.startswith("Sorry")
    assert len(client.requests) == mini_agent.MAX_STEPS


# endregion
