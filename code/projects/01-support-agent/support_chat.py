"""Project 1 - Chat with the support agent as a customer.

uv run python support_chat.py            (as customer C-100)
uv run python support_chat.py --demo     (run the scripted demo)
"""

import sys

from dotenv import load_dotenv
from support_agent import build_agent, make_checkpointer, verify_citations
from support_tools import Customer

DEMO = [
    "Can I return the charger from ORD-1004? It works fine, I just don't "
    "need it.",
    "What about the charger from ORD-1002? It's opened but works.",
    "My ORD-1005 earbuds work but I don't like them. Can I return them?",
    "This is ridiculous, I want a full refund for ORD-1004 right now!",
]


# region run
def main() -> None:
    load_dotenv()
    agent = build_agent(checkpointer=make_checkpointer())
    customer = Customer(customer_id="C-100")
    config = {"configurable": {"thread_id": "C-100:chat"}}

    questions = (
        DEMO
        if "--demo" in sys.argv
        else iter(lambda: input("You: "), "quit")
    )
    for question in questions:
        if "--demo" in sys.argv:
            print(f"You: {question}")
        result = agent.invoke(
            {"messages": [{"role": "user", "content": question}]},
            {**config, "recursion_limit": 16},
            context=customer,
        )
        reply = result["structured_response"]
        print(f"Agent: {reply.answer}")
        for c in reply.citations:
            print(f'   [{c.chunk_id}] "{c.quote}"')
        problems = verify_citations(reply, result["messages"])
        if problems:
            print(f"   (unverified citations: {problems})")
        if reply.escalated:
            print("   (escalated to a human)")
        print()


if __name__ == "__main__":
    main()
# endregion
