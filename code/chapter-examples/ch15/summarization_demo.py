"""Chapter 15 - Keep long conversations small with summarization."""

import os

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import SummarizationMiddleware
from langgraph.checkpoint.memory import InMemorySaver

load_dotenv()

# region agent
agent = create_agent(
    model=os.environ["MODEL"],
    system_prompt="You are a friendly shopping assistant for Northwind "
    "Gadgets. Never name other brands. Answer in one sentence.",
    middleware=[
        SummarizationMiddleware(
            model=os.environ["MODEL"],  # The model that writes summaries.
            trigger=(
                "messages",
                8,
            ),  # Summarize once there are 8 messages...
            keep=("messages", 4),  # ...keeping the 4 most recent as-is.
        )
    ],
    checkpointer=InMemorySaver(),
)
# endregion

# region chat
config = {"configurable": {"thread_id": "long-chat"}}
questions = [
    "Hi! I'm Priya and I'm shopping for headphones.",
    "I mostly listen to podcasts on the train.",
    "My budget is about 150 dollars.",
    "Do noise-cancelling headphones drain battery quickly?",
    "Are over-ear or in-ear better for long commutes?",
    "Remind me: what's my name, budget, and main use?",
]
for question in questions:
    result = agent.invoke(
        {"messages": [{"role": "user", "content": question}]}, config
    )
    stored = agent.get_state(config).values["messages"]
    print(f"[{len(stored)} messages stored] {result['messages'][-1].text}")
# endregion
