"""Project 3 - Talk to the business assistant as a staff member.

uv run python business_cli.py manager "Which products are low on stock?"
uv run python business_cli.py viewer  "Order 20 Lumi bulbs"
"""

import asyncio
import sys

from business_assistant import Staff, build_assistant, default_model
from business_db import PostgresAuditLog
from dotenv import load_dotenv
from langgraph.types import Command


# region approval
def ask_human(request: dict) -> dict:
    """Show a pending action to the human, and return their decision."""
    for action in request["action_requests"]:
        print(f"\n  APPROVAL NEEDED: {action['name']}({action['args']})")
    answer = input("  Approve? [y/N] ").strip().lower()
    if answer == "y":
        return {"type": "approve"}
    return {"type": "reject", "message": "Rejected by the manager."}


# endregion


# region main
async def main(role: str, question: str) -> None:
    load_dotenv()
    staff = Staff(user_id=f"{role}-1", role=role)
    agent = await build_assistant(
        default_model(), staff, PostgresAuditLog()
    )
    config = {"configurable": {"thread_id": "cli"}, "recursion_limit": 20}

    result = await agent.ainvoke(
        {"messages": [{"role": "user", "content": question}]},
        config,
        context=staff,
    )
    # The agent may pause for approval, possibly more than once.
    while "__interrupt__" in result:
        decision = ask_human(result["__interrupt__"][0].value)
        result = await agent.ainvoke(
            Command(resume={"decisions": [decision]}), config, context=staff
        )
    print(f"\nAssistant: {result['messages'][-1].text}")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], " ".join(sys.argv[2:])))
# endregion
