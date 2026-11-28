"""Chapter 8 - One complete tool call with Gemini, step by step."""

import json

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client()
MODEL = "gemini-3.5-flash-lite"

# Fake order data. In a real app this would be a database query.
ORDERS = {
    "ORD-1001": {
        "status": "in_transit",
        "carrier": "FastShip",
        "eta": "2026-12-03",
    },
    "ORD-1002": {
        "status": "delivered",
        "carrier": "FastShip",
        "eta": "2026-11-20",
    },
}


# Step 1: the real Python function the model will be able to "use".
def get_order_status(order_id: str) -> dict:
    """Return the status of one order, or an error if it does not exist."""
    order = ORDERS.get(order_id.strip().upper())
    if order is None:
        return {"error": f"No order found with ID {order_id}"}
    return {"order_id": order_id, **order}


# Step 2: describe the function to the model with a JSON schema.
# region declaration
order_status_declaration = types.FunctionDeclaration(
    name="get_order_status",
    description="Get the current status, carrier, and estimated delivery "
    "date of a customer's order. Use this whenever the user asks "
    "about an order.",
    parameters_json_schema={
        "type": "object",
        "properties": {
            "order_id": {
                "type": "string",
                "description": "The order ID, for example ORD-1001.",
            }
        },
        "required": ["order_id"],
    },
)
# endregion

config = types.GenerateContentConfig(
    system_instruction="You are a support assistant for Northwind Gadgets. "
    "Use tools to look up orders. Never guess an order's status.",
    tools=[types.Tool(function_declarations=[order_status_declaration])],
)

# Step 3: send the user's question together with the tool description.
contents = [
    types.Content(
        role="user",
        parts=[types.Part(text="Where is my order ORD-1001?")],
    )
]
response = client.models.generate_content(
    model=MODEL, contents=contents, config=config
)

# Step 4: the model replies with a function call instead of text.
call = response.function_calls[0]
print(f"Model wants to call: {call.name}({json.dumps(call.args)})")

# Step 5: OUR code runs the function. The model never runs anything itself.
result = get_order_status(**call.args)
print(f"Tool result: {result}")

# Step 6: send back the model's call and the result, then ask again.
contents.append(response.candidates[0].content)
contents.append(
    types.Content(
        role="user",
        parts=[
            types.Part(
                function_response=types.FunctionResponse(
                    id=call.id,  # Links this result to the model's request.
                    name=call.name,
                    response=result,
                )
            )
        ],
    )
)
final = client.models.generate_content(
    model=MODEL, contents=contents, config=config
)

# Step 7: now the model can answer using real data.
print(f"\nFinal answer: {final.text}")
