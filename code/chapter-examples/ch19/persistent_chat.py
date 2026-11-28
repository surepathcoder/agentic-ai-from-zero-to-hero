"""Chapter 19 - Conversations that survive restarts, saved in SQLite.

Run it twice, as two separate programs:
    uv run python persistent_chat.py alex "Hi, I'm Alex. Is ORD-1001 late?"
    uv run python persistent_chat.py alex "What's my name?"
"""

import os
import sqlite3
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langgraph.checkpoint.sqlite import SqliteSaver

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ch18"))
from agent_graph import build_graph  # noqa: E402

# region saver
DB_PATH = Path(__file__).with_name("support_threads.sqlite")


def open_checkpointer() -> SqliteSaver:
    # check_same_thread=False lets LangGraph use the connection from
    # its worker threads.
    connection = sqlite3.connect(DB_PATH, check_same_thread=False)
    return SqliteSaver(connection)


# endregion

# region run
if __name__ == "__main__":
    load_dotenv()
    thread_id, text = sys.argv[1], " ".join(sys.argv[2:])
    graph = build_graph(
        init_chat_model(os.environ["MODEL"]),
        checkpointer=open_checkpointer(),
    )
    config = {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": 10,
    }
    result = graph.invoke(
        {"messages": [{"role": "user", "content": text}]}, config
    )
    print(result["messages"][-1].text)
    print(
        f"(thread '{thread_id}' now has {len(result['messages'])} messages)"
    )
# endregion
