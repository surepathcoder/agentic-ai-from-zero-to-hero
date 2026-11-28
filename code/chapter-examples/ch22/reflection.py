"""Chapter 22 - Reflection: draft, critique, revise (a bounded loop)."""

import os
from typing import TypedDict

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

MAX_REVISIONS = 2

RULES = """Rules for customer replies at Northwind Gadgets:
1. Apologize once, sincerely, without blaming the customer.
2. Never promise refunds, replacements, or delivery dates.
3. Give one concrete next step the customer can take.
4. At most 80 words."""


# region state
class ReplyState(TypedDict):
    complaint: str
    draft: str
    feedback: list[str]
    approved: bool
    revisions: int


class Critique(BaseModel):
    approved: bool = Field(description="True only if ALL rules are met.")
    problems: list[str] = Field(description="Each broken rule, briefly.")


# endregion


# region route
def next_step(state: ReplyState) -> str:
    # Stop when approved, or when we've revised enough times.
    if state["approved"] or state["revisions"] > MAX_REVISIONS:
        return END
    return "write_draft"


# endregion


# region build
def build_graph(model):
    def write_draft(state: ReplyState) -> dict:
        if state.get("feedback"):
            prompt = (
                f"{RULES}\n\nRevise this reply to fix these problems: "
                f"{state['feedback']}\n\nReply:\n{state['draft']}"
            )
        else:
            # The first draft only aims to please. The critic enforces
            # the rules, which is the point of reflection.
            prompt = (
                "Write a warm, generous reply to this customer "
                f"complaint:\n{state['complaint']}"
            )
        draft = model.invoke(prompt).text
        return {"draft": draft, "revisions": state.get("revisions", 0) + 1}

    def critique(state: ReplyState) -> dict:
        result = model.with_structured_output(Critique).invoke(
            f"{RULES}\n\nCheck this reply strictly against the rules.\n\n"
            f"Reply:\n{state['draft']}"
        )
        return {"approved": result.approved, "feedback": result.problems}

    builder = StateGraph(ReplyState)
    builder.add_node("write_draft", write_draft)
    builder.add_node("critique", critique)
    builder.add_edge(START, "write_draft")
    builder.add_edge("write_draft", "critique")
    builder.add_conditional_edges(
        "critique", next_step, ["write_draft", END]
    )
    return builder.compile()


# endregion

# region run
if __name__ == "__main__":
    load_dotenv()
    graph = build_graph(init_chat_model(os.environ["MODEL"]))
    complaint = (
        "Third time my order is late!! I want my money back AND free "
        "shipping forever, or I'm leaving a 1-star review."
    )
    # Stream the updates so we can watch each round of the loop.
    for update in graph.stream(
        {"complaint": complaint, "revisions": 0}, stream_mode="updates"
    ):
        for node, changes in update.items():
            if node == "write_draft":
                print(f"--- draft {changes['revisions']} ---")
                print(changes["draft"][:300])
            else:
                verdict = "APPROVED" if changes["approved"] else "REJECTED"
                print(f"critic: {verdict} {changes['feedback']}\n")
# endregion
