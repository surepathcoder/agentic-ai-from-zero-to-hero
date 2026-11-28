"""Project 2 - Run the research agent and write a Markdown report.

uv run python research_cli.py "your research question"
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from research_graph import Report, ResearchPlan, build_graph
from research_sources import Source


# region llm_steps
def make_steps(model):
    def planner(question: str) -> ResearchPlan:
        return model.with_structured_output(ResearchPlan).invoke(
            "Write 2-3 short search queries (a few keywords each) to "
            f"research this question:\n{question}"
        )

    def writer(question: str, sources: list[Source], problems) -> Report:
        material = "\n\n".join(
            f"[{s.id}] {s.title} ({s.origin})\n{s.text}" for s in sources
        )
        fix = f"\nFix these problems: {problems}" if problems else ""
        return model.with_structured_output(Report).invoke(
            "Write a research report answering the question, using ONLY "
            "the sources. Cite source IDs (like S1) for every finding. "
            "List what the sources don't settle as open questions."
            f"{fix}\n\nQuestion: {question}\n\n"
            f"Sources:\n{material or '(none found)'}"
        )

    return planner, writer


# endregion


# region render
def render_markdown(state: dict) -> str:
    report = state["report"]
    lines = [f"# {report.title}", "", report.summary, "", "## Findings", ""]
    lines += [
        f"- {f.claim} [{', '.join(f.source_ids)}]" for f in report.findings
    ]
    lines += ["", "## Open questions", ""]
    lines += [f"- {q}" for q in report.open_questions]
    # List only the sources the report actually cites.
    cited = {sid for f in report.findings for sid in f.source_ids}
    used = [s for s in state["sources"] if s.id in cited]
    lines += ["", "## Sources", ""]
    lines += [f"- [{s.id}] {s.title}. {s.url}" for s in used]
    unused = len(state["sources"]) - len(used)
    if unused:
        lines += ["", f"({unused} other sources were found but not used.)"]
    if state["problems"]:
        lines += ["", f"> Unverified citations: {state['problems']}"]
    if state["errors"]:
        lines += ["", f"> Sources that failed: {state['errors']}"]
    return "\n".join(lines) + "\n"


# endregion

# region main
if __name__ == "__main__":
    load_dotenv()
    question = " ".join(sys.argv[1:]) or (
        "What is retrieval-augmented generation, and what are its main "
        "limitations?"
    )
    graph = build_graph(*make_steps(init_chat_model(os.environ["MODEL"])))
    state = graph.invoke(
        {"question": question, "errors": [], "rewrites": 0}
    )
    markdown = render_markdown(state)
    Path(__file__).with_name("report.md").write_text(
        markdown, encoding="utf-8"
    )
    print(markdown)
# endregion
