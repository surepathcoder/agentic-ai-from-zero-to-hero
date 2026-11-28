"""Chapter 7 - Pydantic basics. Runs offline: no API key needed."""

from typing import Literal

from pydantic import BaseModel, Field, ValidationError


class TicketTriage(BaseModel):
    category: Literal["shipping", "billing", "returns", "product", "other"]
    urgency: Literal["low", "medium", "high"]
    order_id: str | None = None
    summary: str = Field(max_length=200)


# 1. Valid JSON text becomes a typed Python object.
good = (
    '{"category": "shipping", "urgency": "high",'
    ' "order_id": "ORD-1001", "summary": "Late order"}'
)
ticket = TicketTriage.model_validate_json(good)
print(ticket.category, ticket.urgency, ticket.order_id)

# 2. Invalid data raises a ValidationError that explains every problem.
bad = '{"category": "delivery", "urgency": "urgent!!", "summary": "Late"}'
try:
    TicketTriage.model_validate_json(bad)
except ValidationError as error:
    print(f"\n{error.error_count()} problems found:")
    for problem in error.errors():
        print(f"- {problem['loc'][0]}: {problem['msg']}")

# 3. Pydantic can describe the shape as a JSON schema for the model.
print(
    "\nSchema properties:",
    list(TicketTriage.model_json_schema()["properties"]),
)
