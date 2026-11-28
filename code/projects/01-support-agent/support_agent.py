"""Project 1 - The customer support agent."""

import json
import os
from datetime import date
from pathlib import Path

from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware
from langchain.agents.structured_output import ToolStrategy
from langchain_chroma import Chroma
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from pydantic import BaseModel, Field
from support_data import CHROMA_DIR, DB_PATH
from support_tools import Customer, make_tools

# region schema
SYSTEM_PROMPT = """You are the customer support agent for Northwind Gadgets.
Rules:
- Use search_help for policy and product questions, and cite chunks.
- Use get_my_order for order details. Only discuss the customer's orders.
- ALWAYS call check_return_eligibility before saying whether something
  can be returned. Never work out dates or eligibility yourself.
- Escalate to a human (escalate_to_human) for refund requests, angry
  customers, or problems the tools can't solve. Never promise refunds.
- Never mention tool names. Be brief and friendly."""


class Citation(BaseModel):
    chunk_id: str
    quote: str = Field(description="Exact words from that chunk.")


class SupportAnswer(BaseModel):
    answer: str = Field(description="The reply to the customer.")
    citations: list[Citation] = Field(
        default_factory=list, description="For facts from help documents."
    )
    escalated: bool = Field(description="True if a ticket was created.")


# endregion


# region build
def open_store() -> Chroma:
    return Chroma(
        collection_name="support_docs",
        embedding_function=GoogleGenerativeAIEmbeddings(
            model="gemini-embedding-001", output_dimensionality=768
        ),
        persist_directory=str(CHROMA_DIR),
    )


def build_agent(
    model=None,
    store=None,
    db_path: Path = DB_PATH,
    checkpointer=None,
    today=date.today,
):
    return create_agent(
        model=model or os.environ["MODEL"],
        tools=make_tools(db_path, store or open_store(), today),
        system_prompt=SYSTEM_PROMPT,
        context_schema=Customer,
        response_format=ToolStrategy(SupportAnswer),
        middleware=[ModelCallLimitMiddleware(run_limit=8)],
        checkpointer=checkpointer,
    )


# endregion


# region checkpointer
def make_checkpointer() -> InMemorySaver:
    # The checkpointer saves our SupportAnswer object. LangGraph only
    # restores custom classes we explicitly allow (a safety feature).
    allowed = [
        ("support_agent", "SupportAnswer"),
        ("support_agent", "Citation"),
    ]
    return InMemorySaver(
        serde=JsonPlusSerializer(allowed_msgpack_modules=allowed)
    )


# endregion


# region verify
def verify_citations(reply: SupportAnswer, messages) -> list[str]:
    """Check citations against what search_help actually returned."""
    seen = {}
    for m in messages:
        if m.type == "tool" and m.name == "search_help":
            seen.update(
                {c["chunk_id"]: c["text"] for c in json.loads(m.text)}
            )
    problems = []
    for c in reply.citations:
        if c.chunk_id not in seen:
            problems.append(f"unknown chunk {c.chunk_id}")
        elif c.quote.strip().lower() not in seen[c.chunk_id].lower():
            problems.append(f"quote not found in {c.chunk_id}")
    return problems


# endregion
