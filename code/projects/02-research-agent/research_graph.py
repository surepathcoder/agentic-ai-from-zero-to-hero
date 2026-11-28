"""Project 2 - The research agent: plan -> gather -> write -> check."""

import operator
from collections.abc import Callable
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field
from research_sources import (
    Source,
    SourceError,
    search_arxiv,
    search_wikipedia,
)

MAX_QUERIES = 3
MAX_REWRITES = 1


# region schemas
class ResearchPlan(BaseModel):
    queries: list[str] = Field(
        description="2-3 short search queries covering the question.",
        max_length=MAX_QUERIES,
    )


class Finding(BaseModel):
    claim: str = Field(description="One factual statement.")
    source_ids: list[str] = Field(
        description="IDs like S1 that support it."
    )


class Report(BaseModel):
    title: str
    summary: str = Field(description="3-4 sentence answer to the question.")
    findings: list[Finding]
    open_questions: list[str] = Field(
        description="What the sources did not settle."
    )


# endregion


# region state
class ResearchState(TypedDict):
    question: str
    queries: list[str]
    sources: list[Source]
    errors: Annotated[list[str], operator.add]
    report: Report | None
    problems: list[str]
    rewrites: int


# endregion


# region checks
def citation_problems(report: Report, sources: list[Source]) -> list[str]:
    """Every finding must cite at least one gathered source."""
    known = {s.id for s in sources}
    problems = []
    for i, finding in enumerate(report.findings, 1):
        if not finding.source_ids:
            problems.append(f"finding {i} cites no source")
        for sid in finding.source_ids:
            if sid not in known:
                problems.append(f"finding {i} cites unknown source {sid}")
    return problems


def after_check(state: ResearchState) -> str:
    if state["problems"] and state["rewrites"] < MAX_REWRITES:
        return "write"
    return END


# endregion


# region graph
def build_graph(
    planner: Callable[[str], ResearchPlan],
    writer: Callable[[str, list[Source], list[str]], Report],
    searches: tuple[Callable[[str], list[Source]], ...] = (
        search_wikipedia,
        search_arxiv,
    ),
):
    def plan(state: ResearchState) -> dict:
        queries = planner(state["question"]).queries[:MAX_QUERIES]
        return {"queries": queries}

    def gather(state: ResearchState) -> dict:
        sources, errors, seen = [], [], set()
        for query in state["queries"]:
            for search in searches:
                try:
                    results = search(query)
                except SourceError as error:
                    errors.append(str(error))  # Record it and carry on.
                    continue
                for source in results:
                    if source.url not in seen:  # Drop duplicates.
                        seen.add(source.url)
                        source.id = f"S{len(sources) + 1}"
                        sources.append(source)
        return {"sources": sources, "errors": errors}

    def write(state: ResearchState) -> dict:
        report = writer(
            state["question"], state["sources"], state.get("problems", [])
        )
        # Count only real rewrites: writes that follow a failed check.
        rewrites = state["rewrites"] + (1 if state.get("problems") else 0)
        return {"report": report, "rewrites": rewrites}

    def check(state: ResearchState) -> dict:
        return {
            "problems": citation_problems(state["report"], state["sources"])
        }

    builder = StateGraph(ResearchState)
    builder.add_node("plan", plan)
    builder.add_node("gather", gather)
    builder.add_node("write", write)
    builder.add_node("check", check)
    builder.add_edge(START, "plan")
    builder.add_edge("plan", "gather")
    builder.add_edge("gather", "write")
    builder.add_edge("write", "check")
    builder.add_conditional_edges("check", after_check, ["write", END])
    return builder.compile()


# endregion
