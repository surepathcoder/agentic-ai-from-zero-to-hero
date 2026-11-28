"""Chapter 26 - Agentic RAG: the agent searches, then cites its sources.

Run build_index.py from Chapter 24 first.
"""

import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.structured_output import ToolStrategy
from langchain.tools import tool
from langchain_chroma import Chroma
from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ch24"))
from knowledge import get_embeddings  # noqa: E402

CHROMA_DIR = Path(__file__).resolve().parents[2] / "chroma_db"


# region tool
def make_search_tool(store):
    @tool(parse_docstring=True)
    def search_knowledge_base(query: str) -> list[dict]:
        """Search Northwind's help documents. Call it again with different
        words if the results don't answer the question.

        Args:
            query: What to look for, in plain words.
        """
        docs = store.similarity_search(query, k=3)
        # Each result carries an ID the model must cite.
        return [
            {
                "chunk_id": d.id,
                "section": d.metadata.get("section", ""),
                "text": d.page_content,
            }
            for d in docs
        ]

    return search_knowledge_base


# endregion


# region schema
class Citation(BaseModel):
    chunk_id: str = Field(description="The chunk_id of a search result.")
    quote: str = Field(
        description="A short exact quote from that chunk that supports "
        "the answer."
    )


class CitedAnswer(BaseModel):
    answer: str = Field(description="The answer for the customer.")
    citations: list[Citation] = Field(
        description="Evidence for every factual claim. Empty if unknown."
    )
    found_answer: bool = Field(
        description="False if the documents don't answer the question."
    )


# endregion


# region verify
def verify_citations(answer: CitedAnswer, retrieved: dict[str, str]):
    """Check every citation against the chunks the agent actually saw.

    Returns a list of problems. Empty means every citation checks out.
    """
    problems = []
    for citation in answer.citations:
        text = retrieved.get(citation.chunk_id)
        if text is None:
            problems.append(f"unknown chunk {citation.chunk_id}")
        elif citation.quote.strip().lower() not in text.lower():
            problems.append(f"quote not found in {citation.chunk_id}")
    return problems


def retrieved_chunks(messages) -> dict[str, str]:
    """Collect every chunk returned by search tools in this run."""
    chunks = {}
    for message in messages:
        if (
            message.type == "tool"
            and message.name == "search_knowledge_base"
        ):
            for item in json.loads(message.text):
                chunks[item["chunk_id"]] = item["text"]
    return chunks


# endregion


# region agent
def build_agent(store, model=None):
    return create_agent(
        model=model or os.environ["MODEL"],
        tools=[make_search_tool(store)],
        system_prompt="You answer Northwind Gadgets customer questions "
        "using ONLY the help documents. Always search first. Cite the "
        "chunk_id and an exact quote for each fact. If the documents "
        "don't contain the answer, say so and set found_answer to false.",
        response_format=ToolStrategy(CitedAnswer),
    )


# endregion

# region run
if __name__ == "__main__":
    load_dotenv()
    store = Chroma(
        collection_name="northwind_docs",
        embedding_function=get_embeddings(),
        persist_directory=str(CHROMA_DIR),
    )
    agent = build_agent(store)
    for question in [
        "I opened my earbuds but they're faulty. Can I return them, and "
        "who pays return shipping?",
        "Do you ship to Mexico?",
    ]:
        result = agent.invoke(
            {"messages": [{"role": "user", "content": question}]},
            config={"recursion_limit": 10},
        )
        reply = result["structured_response"]
        searches = [
            call["args"]["query"]
            for m in result["messages"]
            for call in getattr(m, "tool_calls", [])
            if call["name"] == "search_knowledge_base"
        ]
        print(f"Q: {question}\nSearches: {searches}")
        print(f"A: {reply.answer}  (found_answer={reply.found_answer})")
        for c in reply.citations:
            print(f'   [{c.chunk_id}] "{c.quote}"')
        problems = verify_citations(
            reply, retrieved_chunks(result["messages"])
        )
        print(f"Citation check: {problems or 'all citations verified'}\n")
# endregion
