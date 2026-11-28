"""Chapter 30 - Authorization and input validation enforced in code."""

from dataclasses import dataclass
from typing import Annotated, Literal

from langchain.tools import ToolRuntime, tool
from pydantic import Field

REFUNDS: list[str] = []
AUDIT_LOG: list[str] = []  # Who tried what, allowed or not.


# region context
@dataclass
class StaffContext:
    user_id: str
    role: Literal["support_agent", "manager"]


# Refund limits per role, in US dollars.
REFUND_LIMITS = {"support_agent": 50.0, "manager": 500.0}
# endregion


# region tool
@tool
def refund_order(
    # Validation: the schema itself rejects malformed input.
    order_id: Annotated[
        str, Field(pattern=r"^ORD-\d{4}$", description="e.g. ORD-1001")
    ],
    amount: Annotated[
        float, Field(gt=0, le=1000, description="Amount in US dollars")
    ],
    runtime: ToolRuntime[StaffContext],
) -> str:
    """Refund an amount to the customer of an order."""
    staff = runtime.context  # Who is really asking: set by the app.
    limit = REFUND_LIMITS[staff.role]
    if amount > limit:
        AUDIT_LOG.append(f"DENIED {staff.user_id} {order_id} ${amount}")
        return (
            f"Not allowed: a {staff.role} can refund at most ${limit:.0f}. "
            "Ask a manager."
        )
    REFUNDS.append(f"{order_id}: ${amount:.2f}")
    AUDIT_LOG.append(f"OK {staff.user_id} {order_id} ${amount}")
    return f"Refunded ${amount:.2f} for {order_id}."


# endregion
