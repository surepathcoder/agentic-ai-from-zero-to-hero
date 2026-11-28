"""Chapter 14 - An agent that returns structured data at the end."""

import os
import sys
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.structured_output import ToolStrategy
from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ch12"))
from northwind_tools import TOOLS  # noqa: E402

load_dotenv()


# region schema
class SupportReply(BaseModel):
    """The final result our application needs from every conversation."""

    answer: str = Field(description="The reply to show the customer.")
    category: Literal["shipping", "returns", "warranty", "other"]
    order_ids: list[str] = Field(
        default_factory=list, description="Order IDs mentioned."
    )
    needs_human: bool = Field(
        description="True if a human agent should follow up."
    )


# endregion

# region agent
agent = create_agent(
    model=os.environ["MODEL"],
    tools=TOOLS,
    system_prompt="You are the Northwind Gadgets support agent. "
    "Use tools for facts. Ask for a human if the customer is upset "
    "or wants something you cannot do.",
    # ToolStrategy: the model "answers" by calling a hidden tool whose
    # arguments must match SupportReply. Works with any tool-calling model.
    response_format=ToolStrategy(SupportReply),
)

result = agent.invoke(
    {
        "messages": [
            {
                "role": "user",
                "content": "ORD-1001 is late again and I'm really annoyed. "
                "I want a refund for the shipping cost.",
            }
        ]
    }
)
reply = result["structured_response"]
print(reply)
print("Escalate to a human?", reply.needs_human)
# endregion
