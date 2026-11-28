"""Chapter 14 - Conversations that remember, with a checkpointer."""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ch12"))
from northwind_tools import TOOLS  # noqa: E402

load_dotenv()

# region agent
agent = create_agent(
    model=os.environ["MODEL"],
    tools=TOOLS,
    system_prompt="You are the Northwind Gadgets support agent. "
    "Use tools for facts. Keep answers to one or two sentences.",
    # The checkpointer saves the conversation after every step.
    checkpointer=InMemorySaver(),
)
# endregion


# region ask
def ask(thread_id: str, text: str) -> str:
    # Messages with the same thread_id belong to the same conversation.
    config = {"configurable": {"thread_id": thread_id}}
    result = agent.invoke(
        {"messages": [{"role": "user", "content": text}]}, config
    )
    return result["messages"][-1].text


print("A1:", ask("alex-1", "Hi, I'm Alex. Is ORD-1001 delayed?"))
print(
    "A2:", ask("alex-1", "What's my name, and which order did I ask about?")
)
print("B1:", ask("sam-1", "What's my name?"))
# endregion
