"""Chapter 19 - Inspect every saved step, and "time travel" back."""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langgraph.checkpoint.memory import InMemorySaver

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ch18"))
from agent_graph import build_graph  # noqa: E402

load_dotenv()
graph = build_graph(
    init_chat_model(os.environ["MODEL"]), checkpointer=InMemorySaver()
)
config = {"configurable": {"thread_id": "t1"}, "recursion_limit": 10}
graph.invoke(
    {"messages": [{"role": "user", "content": "Is ORD-1001 late?"}]}, config
)

# region state
snapshot = graph.get_state(config)
print("Next node:", snapshot.next)  # () means the run has finished.
print("Messages:", len(snapshot.values["messages"]))
print("Final answer:", snapshot.values["messages"][-1].text[:60], "...")
# endregion

# region history
print("\nHistory (newest first):")
history = list(graph.get_state_history(config))
for step in history:
    print(
        f"  step {step.metadata['step']:>2}  next={step.next!s:<12}"
        f" messages={len(step.values.get('messages', []))}"
    )
# endregion

# region replay
# Find the checkpoint just before the model wrote its final answer...
before_answer = next(
    s for s in history if s.next == ("model",) and s.metadata["step"] > 1
)
# ...and run again from there. Only the last model call is repeated.
replayed = graph.invoke(None, before_answer.config)
print("\nReplayed answer:", replayed["messages"][-1].text[:60], "...")
# endregion
