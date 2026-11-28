"""Chapter 7 - Structured output: a customer message becomes data."""

from typing import Literal

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

load_dotenv()
client = genai.Client()


class TicketTriage(BaseModel):
    """The shape of data we want back from the model."""

    category: Literal["shipping", "billing", "returns", "product", "other"]
    urgency: Literal["low", "medium", "high"]
    order_id: str | None = Field(
        default=None,
        description="Order ID like ORD-1001, if the customer gave one.",
    )
    summary: str = Field(
        description="One short sentence describing the problem."
    )


def triage(message: str) -> TicketTriage:
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=f"Classify this customer support message:\n\n{message}",
        config=types.GenerateContentConfig(
            # Ask for JSON that matches our Pydantic model's schema.
            response_mime_type="application/json",
            response_schema=TicketTriage,
        ),
    )
    # The SDK validates the JSON and gives us a TicketTriage object.
    return response.parsed


if __name__ == "__main__":
    ticket = triage(
        "My order ORD-1001 was supposed to arrive last week and it still "
        "hasn't come. I need it for a trip on Friday!"
    )
    print(ticket)
    print(f"Category: {ticket.category}, urgency: {ticket.urgency}")
    print(ticket.model_dump_json(indent=2))
