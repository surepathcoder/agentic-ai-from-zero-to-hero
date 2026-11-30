"""Watch Nova work in the terminal: every step, tool result, and approval.

uv run python -m support_web.demo

Uses its own fresh demo database in var/demo/, so it never changes the
data the web app uses.
"""

import asyncio
import json
import textwrap

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model

from support_web.agent import (
    build_index,
    build_web_agent,
    make_web_checkpointer,
    open_store,
    run_turn,
)
from support_web.config import CODE_DIR, load_settings
from support_web.db import connect, now
from support_web.seed import seed

SCRIPT = [
    "My charger order still hasn't arrived. What's going on?",
    "Can I return the charger from ORD-1002? It works fine.",
]


def short(data) -> str:
    """A tool result, trimmed to fit the screen."""
    if isinstance(data, dict):
        data = {
            k: v for k, v in data.items() if k not in ("events", "text")
        }
    elif isinstance(data, list):
        data = f"[{len(data)} items]"
    return json.dumps(data)


def show(prefix: str, text: str) -> None:
    """Print text wrapped to fit a book page, keeping line breaks."""
    lines = []
    for paragraph in text.replace("**", "").splitlines():
        lines += textwrap.wrap(paragraph, 68) or [""]
    print(prefix + lines[0])
    for line in lines[1:]:
        print(" " * len(prefix) + line)


# region demo
async def main() -> None:
    load_dotenv(CODE_DIR / ".env")
    settings = load_settings()
    db_path = settings.data_dir / "demo" / "support.db"
    seed(db_path)  # Fresh fictional data every run.
    store = open_store(settings.chroma_dir)
    if not store.get(limit=1)["ids"]:
        build_index(store)
    model = init_chat_model(settings.model, max_retries=1)
    fallback = settings.fallback_model and init_chat_model(
        settings.fallback_model
    )
    agent = build_web_agent(
        model, store, db_path, make_web_checkpointer(), fallback=fallback
    )
    with connect(db_path) as conn:
        conn.execute(
            "INSERT INTO conversations (id, customer_id, title, "
            "created_at, updated_at) "
            "VALUES ('demo', 'C-100', 'Demo', ?, ?)",
            (now(), now()),
        )

    for text in SCRIPT:
        show("You: ", text)
        turn = {"text": text}
        while turn:
            events = run_turn(agent, db_path, "C-100", "demo", **turn)
            turn = None
            async for event in events:
                if event["type"] == "step":
                    show("  · ", event["label"])
                elif event["type"] == "card":
                    show("  ← ", f"{event['tool']}: {short(event['data'])}")
                elif event["type"] == "approval":
                    for action in event["actions"]:
                        show("  ? ", f"Approve: {action['label']}")
                    print("    (the customer clicks Approve)")
                    turn = {"approve": True}  # Resume the paused run.
                elif event["type"] == "answer":
                    show("Nova: ", event["text"])
                elif event["type"] == "error":
                    show("Error: ", event["message"])
        print()


# endregion


if __name__ == "__main__":
    asyncio.run(main())
