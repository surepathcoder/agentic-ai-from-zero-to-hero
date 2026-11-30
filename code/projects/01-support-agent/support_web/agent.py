"""The web agent: the book's agent with more tools, and one chat turn.

Reused from the book unchanged: the four tools and the return rule
(support_tools.py), the prompt, answer schema, and checkpointer settings
(support_agent.py). The citation check follows the book's verify_citations,
made tolerant of Markdown and "..." in quotes.
"""

import json
import logging
import re
import time
from collections.abc import AsyncIterator
from datetime import date
from pathlib import Path

from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware
from langchain.agents.structured_output import ToolStrategy
from langchain_chroma import Chroma
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_text_splitters import MarkdownHeaderTextSplitter
from support_agent import SYSTEM_PROMPT, SupportAnswer
from support_tools import Customer, make_tools

from support_web.config import DOCS_DIR
from support_web.db import connect, now
from support_web.tools import make_extra_tools

log = logging.getLogger("support")
# Models sometimes paste chunk IDs like [returns-policy#3] into the text.
# The sources are shown separately, so remove them from the answer.
CHUNK_REF = re.compile(r"\s*\[[a-z0-9-]+#\d+(?:,\s*[a-z0-9-]+#\d+)*\]")

WEB_PROMPT = (
    SYSTEM_PROMPT
    + """
- If the customer doesn't give an order ID, use list_my_orders and ask
  which order they mean when it isn't obvious.
- Use track_order for "where is my order" questions.
- "Can I return X?" is a question: check eligibility and answer, then
  ask if they want to start the return. Call start_return only after
  they say yes, and give them the RA number. Same for cancel_order:
  only when they clearly ask to cancel.
- Write plain text. You may use **bold** for order and RA numbers.
  Put sources only in citations, never chunk IDs in the answer text.
- Today's date is {today}."""
)

STEP_LABELS = {
    "search_help": "Searching the help center",
    "get_my_order": "Looking up order {order_id}",
    "list_my_orders": "Loading your recent orders",
    "track_order": "Tracking order {order_id}",
    "check_return_eligibility": "Checking the returns policy",
    "start_return": "Creating a return for {order_id}",
    "cancel_order": "Trying to cancel {order_id}",
    "escalate_to_human": "Creating a ticket for our team",
}


# region knowledge
def open_store(chroma_dir: Path) -> Chroma:
    return Chroma(
        collection_name="support_docs",
        embedding_function=GoogleGenerativeAIEmbeddings(
            model="gemini-embedding-001", output_dimensionality=768
        ),
        persist_directory=str(chroma_dir),
        collection_configuration={"hnsw": {"space": "cosine"}},
    )


def build_index(store: Chroma, docs_dir: Path = DOCS_DIR) -> int:
    """Split the help docs by heading and index them (as in the book)."""
    splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=[("#", "title"), ("##", "section")]
    )
    chunks = []
    for path in sorted(docs_dir.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        for i, chunk in enumerate(splitter.split_text(text)):
            chunk.metadata["source"] = path.name
            chunk.id = f"{path.stem}#{i}"
            chunks.append(chunk)
    store.add_documents(chunks, ids=[c.id for c in chunks])
    return len(chunks)


# endregion


# region build
def build_web_agent(
    model, store, db_path: Path, checkpointer, today=date.today
):
    tools = make_tools(db_path, store, today) + make_extra_tools(
        db_path, today
    )
    return create_agent(
        model=model,
        tools=tools,
        system_prompt=WEB_PROMPT.format(today=today().isoformat()),
        context_schema=Customer,
        response_format=ToolStrategy(SupportAnswer),
        middleware=[ModelCallLimitMiddleware(run_limit=8)],
        checkpointer=checkpointer,
    )


# endregion


def step_label(name: str, args: dict) -> str | None:
    label = STEP_LABELS.get(name)
    return (
        label.format(order_id=args.get("order_id", "")) if label else None
    )


def normalize(text: str) -> str:
    """Ignore Markdown emphasis, curly quotes, case, and spacing."""
    text = text.replace("*", "").replace("’", "'").lower()
    return " ".join(text.split())


def quote_found(quote: str, chunk: str) -> bool:
    """Every piece of the quote, split at '...', appears word for word."""
    pieces = [normalize(p) for p in re.split(r"\.\.\.|…", quote)]
    pieces = [p.strip(" .,;:") for p in pieces]
    return all(p in normalize(chunk) for p in pieces if p)


def check_each(reply: SupportAnswer, messages) -> list[dict]:
    """Check each citation against what search_help really returned.

    Stricter than "looks right" but kinder than the book's exact match:
    the help docs contain **bold**, and models shorten quotes with '...'.
    """
    seen = {}
    for m in messages:
        if m.type == "tool" and m.name == "search_help":
            seen.update(
                {c["chunk_id"]: c["text"] for c in json.loads(m.text)}
            )
    return [
        {
            **c.model_dump(),
            "verified": c.chunk_id in seen
            and quote_found(c.quote, seen[c.chunk_id]),
        }
        for c in reply.citations
    ]


# region turn
async def run_turn(
    agent, db_path: Path, customer_id: str, conversation_id: str, text: str
) -> AsyncIterator[dict]:
    """One customer message in, progress events and one answer out."""
    started = time.perf_counter()
    with connect(db_path) as conn:
        conn.execute(
            "INSERT INTO messages (conversation_id, role, content, "
            "created_at) VALUES (?, 'user', ?, ?)",
            (conversation_id, text, now()),
        )
        last_ticket = conn.execute(
            "SELECT COALESCE(MAX(id), 0) FROM tickets"
        ).fetchone()[0]

    # The customer ID is part of the thread ID, so a conversation can
    # never be loaded under another customer's account.
    config = {
        "configurable": {"thread_id": f"{customer_id}:{conversation_id}"},
        "recursion_limit": 20,
    }
    tools_used, reply = [], None
    try:
        async for update in agent.astream(
            {"messages": [{"role": "user", "content": text}]},
            config,
            context=Customer(customer_id=customer_id),
            stream_mode="updates",
        ):
            for node_update in update.values():
                if not isinstance(node_update, dict):
                    continue
                # Taken from this run's updates, never from the saved
                # state, which still holds the previous turn's answer.
                reply = node_update.get("structured_response", reply)
                for message in node_update.get("messages", []):
                    for call in getattr(message, "tool_calls", []):
                        label = step_label(call["name"], call["args"])
                        if label:
                            tools_used.append(call["name"])
                            yield {"type": "step", "label": label}
        if reply is None:  # Stopped early, e.g. by the call limit.
            raise RuntimeError("the agent ended without an answer")
        state = (await agent.aget_state(config)).values
    except Exception:
        log.exception("turn failed customer=%s", customer_id)
        yield {
            "type": "error",
            "message": "Sorry, something went wrong on our side. Please "
            "try again, or ask for a person and we'll create a ticket.",
        }
        return

    # A citation counts only if its quote appears in a help-center chunk
    # that search_help really returned in this conversation.
    citations = check_each(reply, state["messages"])
    answer = CHUNK_REF.sub("", reply.answer).strip()
    verified = all(c["verified"] for c in citations) if citations else None

    with connect(db_path) as conn:
        # Trust the database, not the model's claim, about escalation.
        conn.execute(
            "UPDATE tickets SET conversation_id = ? WHERE id > ? "
            "AND customer_id = ? AND conversation_id IS NULL",
            (conversation_id, last_ticket, customer_id),
        )
        tickets = [
            r[0]
            for r in conn.execute(
                "SELECT id FROM tickets WHERE id > ? "
                "AND conversation_id = ?",
                (last_ticket, conversation_id),
            )
        ]
        latency = int((time.perf_counter() - started) * 1000)
        cursor = conn.execute(
            "INSERT INTO messages (conversation_id, role, content, "
            "citations, tools, verified, escalated, latency_ms, "
            "created_at) VALUES (?, 'assistant', ?, ?, ?, ?, ?, ?, ?)",
            (conversation_id, answer, json.dumps(citations),
             json.dumps(tools_used), verified, int(bool(tickets)),
             latency, now()),
        )  # fmt: skip
        conn.execute(
            "UPDATE conversations SET updated_at = ? WHERE id = ?",
            (now(), conversation_id),
        )
    log.info(
        "turn customer=%s tools=%s escalated=%s verified=%s ms=%d",
        customer_id, tools_used, bool(tickets), verified, latency,
    )  # fmt: skip
    yield {
        "type": "answer",
        "id": cursor.lastrowid,
        "text": answer,
        "citations": citations,
        "verified": verified,
        "tickets": tickets,
    }


# endregion
