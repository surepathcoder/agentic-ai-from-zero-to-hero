"""Chapter 22 - Plan first, then execute each step with an agent."""

import operator
import os
import sys
from pathlib import Path
from typing import Annotated, TypedDict

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ch13"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ch12"))
from langchain_agent import build_agent  # noqa: E402

MAX_STEPS = 4


# region state
class PlanState(TypedDict):
    question: str
    plan: list[str]
    results: Annotated[list[str], operator.add]
    answer: str


class Plan(BaseModel):
    steps: list[str] = Field(
        description="2 to 4 short, self-contained lookup steps.",
        max_length=MAX_STEPS,
    )


# endregion


# region route
def more_steps(state: PlanState) -> str:
    """After each step: do the next one, or write the final answer."""
    done = len(state["results"]) >= len(state["plan"])
    return "synthesize" if done else "executor"


# endregion


# region build
def build_graph(model, worker):
    def planner(state: PlanState) -> dict:
        plan = model.with_structured_output(Plan).invoke(
            "Break this customer request into 2-4 lookup steps for a "
            "support agent who can check orders, tracking, and policies. "
            f"Each step must make sense on its own.\n\n{state['question']}"
        )
        return {"plan": plan.steps[:MAX_STEPS]}

    def executor(state: PlanState) -> dict:
        # Do the next step that has no result yet.
        step = state["plan"][len(state["results"])]
        result = worker.invoke(
            {"messages": [{"role": "user", "content": step}]},
            config={"recursion_limit": 8},
        )
        return {"results": [f"{step} -> {result['messages'][-1].text}"]}

    def synthesize(state: PlanState) -> dict:
        findings = "\n".join(state["results"])
        reply = model.invoke(
            "Write a short, friendly reply to the customer using ONLY "
            f"these findings.\n\nQuestion: {state['question']}\n\n"
            f"Findings:\n{findings}"
        )
        return {"answer": reply.text}

    builder = StateGraph(PlanState)
    builder.add_node("planner", planner)
    builder.add_node("executor", executor)
    builder.add_node("synthesize", synthesize)
    builder.add_edge(START, "planner")
    builder.add_edge("planner", "executor")
    builder.add_conditional_edges(
        "executor", more_steps, ["executor", "synthesize"]
    )
    builder.add_edge("synthesize", END)
    return builder.compile()


# endregion

# region run
if __name__ == "__main__":
    load_dotenv()
    model = init_chat_model(os.environ["MODEL"])
    graph = build_graph(model, worker=build_agent(model))
    question = (
        "I ordered ORD-1001 and ORD-1002. Where is each one, and can I "
        "return the charger?"
    )
    result = graph.invoke({"question": question, "results": []})
    print("PLAN:")
    for step in result["plan"]:
        print(f"  - {step}")
    print("\nANSWER:", result["answer"])
# endregion
