"""Chapter 18 - Routing: send each ticket to the right specialist."""

import os
from typing import Literal, TypedDict

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel


class TicketState(TypedDict):
    message: str
    category: str
    reply: str


class Classification(BaseModel):
    category: Literal["shipping", "returns", "other"]


# region router
def route_by_category(state: TicketState) -> str:
    """A routing function: read the state, return the next node's name."""
    if state["category"] == "shipping":
        return "shipping_specialist"
    if state["category"] == "returns":
        return "returns_specialist"
    return "human_queue"


# endregion


# region build
def build_graph(model):
    def classify(state: TicketState) -> dict:
        result = model.with_structured_output(Classification).invoke(
            f"Classify this support message:\n{state['message']}"
        )
        return {"category": result.category}

    def specialist(topic: str, rules: str):
        # A small factory: each specialist is the same code with
        # different instructions.
        def node(state: TicketState) -> dict:
            reply = model.invoke(
                f"You are the Northwind Gadgets {topic} specialist. "
                f"{rules} Reply in two sentences.\n\n"
                f"Customer: {state['message']}"
            )
            return {"reply": reply.text}

        return node

    def human_queue(state: TicketState) -> dict:
        # No LLM here: unclear tickets go to people.
        return {"reply": "Thanks! A team member will reply within 1 day."}

    builder = StateGraph(TicketState)
    builder.add_node("classify", classify)
    builder.add_node(
        "shipping_specialist",
        specialist(
            "shipping", "Standard shipping takes 3-5 business days."
        ),
    )
    builder.add_node(
        "returns_specialist",
        specialist("returns", "Returns are accepted within 30 days."),
    )
    builder.add_node("human_queue", human_queue)

    builder.add_edge(START, "classify")
    # After classify, call route_by_category to choose the next node.
    builder.add_conditional_edges(
        "classify",
        route_by_category,
        ["shipping_specialist", "returns_specialist", "human_queue"],
    )
    for name in [
        "shipping_specialist",
        "returns_specialist",
        "human_queue",
    ]:
        builder.add_edge(name, END)
    return builder.compile()


# endregion

# region run
if __name__ == "__main__":
    load_dotenv()
    graph = build_graph(init_chat_model(os.environ["MODEL"]))
    for message in [
        "How long does delivery to Ohio take?",
        "Can I send back a charger I opened?",
        "I want to talk about a partnership.",
    ]:
        result = graph.invoke({"message": message})
        print(f"[{result['category']}] {message}\n  -> {result['reply']}\n")
# endregion
