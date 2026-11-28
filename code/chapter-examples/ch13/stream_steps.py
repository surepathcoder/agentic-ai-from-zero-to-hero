"""Chapter 13 - Watch the agent work, step by step, with streaming."""

import sys

from dotenv import load_dotenv
from langchain_agent import build_agent

load_dotenv()
agent = build_agent()
question = " ".join(sys.argv[1:]) or "Is ORD-1001 late? Why?"

# region stream
# stream_mode="updates" yields one update per step: {node_name: changes}.
for update in agent.stream(
    {"messages": [{"role": "user", "content": question}]},
    stream_mode="updates",
):
    for node, changes in update.items():
        last = changes["messages"][-1]
        if node == "model" and last.tool_calls:
            for call in last.tool_calls:
                print(f"[model] wants {call['name']}({call['args']})")
        elif node == "model":
            print(f"[model] answer: {last.text}")
        elif node == "tools":
            print(f"[tools] {last.name} -> {last.text[:40]}...")
# endregion
