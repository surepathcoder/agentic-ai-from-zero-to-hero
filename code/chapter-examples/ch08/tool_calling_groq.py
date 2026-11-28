"""Chapter 8 - The same tool call with Groq (OpenAI-style format)."""

import json

from dotenv import load_dotenv
from groq import Groq

load_dotenv()
client = Groq()
MODEL = "openai/gpt-oss-20b"

ORDERS = {
    "ORD-1001": {
        "status": "in_transit",
        "carrier": "FastShip",
        "eta": "2026-12-03",
    },
}


def get_order_status(order_id: str) -> dict:
    order = ORDERS.get(order_id.strip().upper())
    if order is None:
        return {"error": f"No order found with ID {order_id}"}
    return {"order_id": order_id, **order}


# region tools
# In the OpenAI-style format, each tool is a dict with a JSON schema.
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_order_status",
            "description": "Get the current status, carrier, and estimated "
            "delivery date of a customer's order.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "e.g. ORD-1001",
                    }
                },
                "required": ["order_id"],
            },
        },
    }
]
# endregion

messages = [
    {
        "role": "system",
        "content": "You are a support assistant for Northwind "
        "Gadgets. Use tools to look up orders. Never guess.",
    },
    {"role": "user", "content": "Where is my order ORD-1001?"},
]

# region roundtrip
response = client.chat.completions.create(
    model=MODEL, messages=messages, tools=TOOLS
)
assistant_message = response.choices[0].message
tool_call = assistant_message.tool_calls[0]

# Arguments arrive as a JSON *string*, so we parse them.
args = json.loads(tool_call.function.arguments)
print(f"Model wants to call: {tool_call.function.name}({args})")
result = get_order_status(**args)

# Send back the assistant's request and a "tool" message with the result.
# The tool_call_id links the result to the request.
messages.append(assistant_message.model_dump(exclude_none=True))
messages.append(
    {
        "role": "tool",
        "tool_call_id": tool_call.id,
        "content": json.dumps(result),
    }
)

final = client.chat.completions.create(
    model=MODEL, messages=messages, tools=TOOLS
)
print(f"\nFinal answer: {final.choices[0].message.content}")
# endregion
