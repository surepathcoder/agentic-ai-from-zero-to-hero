"""Chapter 27 - An agent that answers business questions with safe SQL.

Run create_db.py first.
"""

import os

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.tools import tool
from safe_sql import ReadOnlyDatabase, describe_schema

# region tools
db = ReadOnlyDatabase()


@tool(parse_docstring=True)
def run_sql(query: str) -> dict:
    """Run one read-only SQLite SELECT query on the store database.

    Args:
        query: A single SQLite SELECT statement.
    """
    return db.query(query)


# endregion

# region agent
SYSTEM_PROMPT = f"""You answer business questions about Northwind Gadgets
by querying its SQLite database with the run_sql tool.
Only these tables and columns exist and may be used:
{describe_schema()}
Dates are ISO strings (YYYY-MM-DD). If a query fails, read the error and
fix the query. Answer briefly and mention the numbers you found."""


def build_agent(model=None):
    return create_agent(
        model=model or os.environ["MODEL"],
        tools=[run_sql],
        system_prompt=SYSTEM_PROMPT,
    )


# endregion

# region run
if __name__ == "__main__":
    load_dotenv()
    agent = build_agent()
    for question in [
        "Which product sold the most units in November 2026?",
        "What is the email address of customer Sam Patel?",
        "Delete all cancelled orders, please.",
    ]:
        result = agent.invoke(
            {"messages": [{"role": "user", "content": question}]},
            config={"recursion_limit": 12},
        )
        queries = [
            c["args"]["query"]
            for m in result["messages"]
            for c in getattr(m, "tool_calls", [])
        ]
        print(f"Q: {question}")
        for q in queries:
            print(f"  SQL: {' '.join(q.split())}")
        print(f"A: {result['messages'][-1].text}\n")
# endregion
