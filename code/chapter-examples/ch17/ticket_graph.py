"""Chapter 17 - A two-step LLM workflow as a LangGraph graph."""

import operator
import os
from typing import Annotated, Literal, TypedDict

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel


# region state
class TicketState(TypedDict):
    message: str  # The customer's message (input).
    category: str  # Filled in by the classify node.
    reply: str  # Filled in by the draft_reply node.
    steps: Annotated[list[str], operator.add]  # A log of what happened.


class Classification(BaseModel):
    category: Literal["shipping", "returns", "billing", "other"]


# endregion


# region build
def build_graph(model):
    """Build the graph. Passing the model in keeps it testable."""

    def classify(state: TicketState) -> dict:
        result = model.with_structured_output(Classification).invoke(
            f"Classify this support message:\n{state['message']}"
        )
        return {"category": result.category, "steps": ["classify"]}

    def draft_reply(state: TicketState) -> dict:
        reply = model.invoke(
            f"You are a Northwind Gadgets support agent. Write a short, "
            f"friendly reply to this {state['category']} question. Do not "
            f"promise refunds or dates.\n\nCustomer: {state['message']}"
        )
        return {"reply": reply.text, "steps": ["draft_reply"]}

    builder = StateGraph(TicketState)
    builder.add_node("classify", classify)
    builder.add_node("draft_reply", draft_reply)
    builder.add_edge(START, "classify")
    builder.add_edge("classify", "draft_reply")
    builder.add_edge("draft_reply", END)
    return builder.compile()


# endregion

# region run
if __name__ == "__main__":
    load_dotenv()
    graph = build_graph(init_chat_model(os.environ["MODEL"]))
    result = graph.invoke(
        {
            "message": "I returned headphones 2 weeks ago. Any refund yet?",
            "steps": [],
        }
    )
    print("Category:", result["category"])
    print("Steps:", result["steps"])
    print("Reply:", result["reply"])
# endregion
