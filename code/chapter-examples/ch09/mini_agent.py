"""Chapter 9 - A complete AI agent built from scratch.

Run it:
    uv run python chapter-examples/ch09/mini_agent.py
    uv run python chapter-examples/ch09/mini_agent.py "Where is ORD-1001?"
"""

# region setup
import json
import sys
from typing import Any, Callable

from dotenv import load_dotenv
from google import genai
from google.genai import types

MODEL = "gemini-3.5-flash-lite"
MAX_STEPS = (
    8  # Hard limit on loop iterations. Never run an agent without one.
)
# endregion

# region data
# --------------------------------------------------------------------------
# 1. Data (fake, in memory). In a real application these would be a
#    database, a carrier's API, and your help-center documents.
# --------------------------------------------------------------------------
ORDERS = {
    "ORD-1001": {
        "status": "in_transit",
        "item": "Aurora ANC Headphones",
        "tracking_number": "TRK-55120",
    },
    "ORD-1002": {
        "status": "delivered",
        "item": "VoltMax 65W Charger",
        "tracking_number": "TRK-55121",
    },
    "ORD-1003": {
        "status": "processing",
        "item": "Lumi Smart Bulb (4-pack)",
        "tracking_number": None,
    },
}

TRACKING = {
    "TRK-55120": [
        {"time": "2 days ago", "event": "Departed regional hub"},
        {"time": "1 day ago", "event": "Delayed: severe weather"},
    ],
    "TRK-55121": [
        {"time": "5 days ago", "event": "Delivered to front door"},
    ],
}

POLICIES = {
    "returns": "Items can be returned within 30 days of delivery if unused "
    "and in original packaging. Refunds take 5-7 business days.",
    "shipping": "Standard shipping takes 3-5 business days. Weather delays "
    "are not covered by the delivery guarantee.",
    "warranty": "All electronics have a 1-year limited warranty covering "
    "manufacturing defects.",
}
# endregion


# region tools
# --------------------------------------------------------------------------
# 2. Tools: plain Python functions that return dictionaries.
# --------------------------------------------------------------------------
def get_order_status(order_id: str) -> dict:
    order = ORDERS.get(order_id.strip().upper())
    if order is None:
        return {"error": f"No order found with ID {order_id}."}
    return {"order_id": order_id, **order}


def get_tracking_events(tracking_number: str) -> dict:
    events = TRACKING.get(tracking_number.strip().upper())
    if events is None:
        return {"error": f"No tracking data for {tracking_number}."}
    return {"tracking_number": tracking_number, "events": events}


def search_policies(topic: str) -> dict:
    text = POLICIES.get(topic.strip().lower())
    if text is None:
        return {
            "error": "Unknown topic. Available topics: "
            + ", ".join(POLICIES)
        }
    return {"topic": topic, "policy": text}


# endregion


# region registry
# The registry maps the names the model uses to the functions we run.
TOOL_FUNCTIONS: dict[str, Callable[..., dict]] = {
    "get_order_status": get_order_status,
    "get_tracking_events": get_tracking_events,
    "search_policies": search_policies,
}
# endregion

# region declarations
# The descriptions the model reads to decide which tool to use.
TOOL_DECLARATIONS = [
    types.FunctionDeclaration(
        name="get_order_status",
        description="Get an order's status, item, and tracking number.",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "order_id": {
                    "type": "string",
                    "description": "e.g. ORD-1001",
                }
            },
            "required": ["order_id"],
        },
    ),
    types.FunctionDeclaration(
        name="get_tracking_events",
        description="Get the carrier's latest tracking events for a "
        "tracking number. Use this to explain delays.",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "tracking_number": {
                    "type": "string",
                    "description": "e.g. TRK-55120",
                }
            },
            "required": ["tracking_number"],
        },
    ),
    types.FunctionDeclaration(
        name="search_policies",
        description="Look up a store policy. "
        "Topics: returns, shipping, warranty.",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "topic": {
                    "type": "string",
                    "enum": ["returns", "shipping", "warranty"],
                }
            },
            "required": ["topic"],
        },
    ),
]
# endregion

# region system
SYSTEM_INSTRUCTION = """You are the support agent for Northwind Gadgets.
- Use the tools to look up orders, tracking, and policies.
- Never guess facts about orders or policies. If a tool returns an error,
  explain the problem to the customer politely.
- Keep answers short and friendly.
- Include tracking numbers when relevant."""
# endregion


# region run_tool
# --------------------------------------------------------------------------
# 3. Running a tool safely.
# --------------------------------------------------------------------------
def run_tool(name: str, args: dict[str, Any]) -> dict:
    """Run one tool. Problems become error messages the model can read."""
    function = TOOL_FUNCTIONS.get(name)
    if function is None:
        return {"error": f"Unknown tool: {name}"}
    try:
        return function(**args)
    except Exception as error:
        # A crash must not stop the agent. Report it to the model instead.
        return {"error": f"{type(error).__name__}: {error}"}


# endregion


# region loop
# --------------------------------------------------------------------------
# 4. The agent loop: observe -> decide -> act -> observe again.
# --------------------------------------------------------------------------
def run_agent(
    question: str, client: genai.Client, verbose: bool = True
) -> str:
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_INSTRUCTION,
        tools=[types.Tool(function_declarations=TOOL_DECLARATIONS)],
    )
    # OBSERVE: the conversation starts with the user's question.
    contents = [
        types.Content(role="user", parts=[types.Part(text=question)])
    ]

    for step in range(1, MAX_STEPS + 1):
        # DECIDE: send everything so far. The model answers or
        # requests tools.
        response = client.models.generate_content(
            model=MODEL, contents=contents, config=config
        )
        contents.append(response.candidates[0].content)

        function_calls = response.function_calls
        if not function_calls:
            return response.text  # STOP: a final answer.

        # ACT: run every requested tool and collect the results.
        result_parts = []
        for call in function_calls:
            args = dict(call.args or {})
            result = run_tool(call.name, args)
            if verbose:
                print(
                    f"  [step {step}] {call.name}({json.dumps(args)})"
                    f" -> {json.dumps(result)}"
                )
            # The id links each result to the call that requested it.
            result_parts.append(
                types.Part(
                    function_response=types.FunctionResponse(
                        id=call.id, name=call.name, response=result
                    )
                )
            )
        # The results become part of what the model observes next time.
        contents.append(types.Content(role="user", parts=result_parts))

    return (
        "Sorry, I couldn't finish this request. "
        "Please contact our support team."
    )


# endregion


# region main
def main() -> None:
    load_dotenv()
    client = genai.Client()

    if len(sys.argv) > 1:  # A question given on the command line.
        print(run_agent(" ".join(sys.argv[1:]), client))
        return

    print("Northwind support agent. Type 'quit' to stop.\n")
    while (question := input("You: ").strip()).lower() not in {
        "quit",
        "exit",
    }:
        if question:
            print(f"Agent: {run_agent(question, client)}\n")


if __name__ == "__main__":
    main()
# endregion
