"""Chapter 13 - The Chapter 9 agent, rebuilt with LangChain's create_agent.

Run it:
    uv run python langchain_agent.py "Where is ORD-1001?"
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent

# region imports
# Reuse the LangChain tools from Chapter 12.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ch12"))
from northwind_tools import TOOLS  # noqa: E402

# endregion

# region agent
SYSTEM_PROMPT = """You are the support agent for Northwind Gadgets.
- Use the tools to look up orders, tracking, and policies.
- Never guess facts about orders or policies. If a tool returns an error,
  explain the problem to the customer politely.
- Keep answers short and friendly.
- Include tracking numbers when relevant."""


def build_agent(model=None):
    """Create the agent. Tests pass in a fake model."""
    return create_agent(
        model=model or os.environ["MODEL"],
        tools=TOOLS,
        system_prompt=SYSTEM_PROMPT,
    )


# endregion


# region show
def show(messages) -> None:
    """Print a readable trace of the conversation."""
    for message in messages:
        if message.type == "human":
            print(f"USER: {message.text}")
        elif message.type == "ai" and message.tool_calls:
            for call in message.tool_calls:
                print(f"AI -> {call['name']}({call['args']})")
        elif message.type == "ai":
            print(f"AI: {message.text}")
        elif message.type == "tool":
            print(f"TOOL {message.name}: {message.text[:44]}...")


# endregion


# region main
def main() -> None:
    load_dotenv()
    agent = build_agent()
    question = " ".join(sys.argv[1:]) or "Where is my order ORD-1001?"

    result = agent.invoke(
        {"messages": [{"role": "user", "content": question}]}
    )

    # result["messages"] holds the whole conversation, including the
    # tool calls and tool results.
    show(result["messages"])


# endregion

if __name__ == "__main__":
    main()
