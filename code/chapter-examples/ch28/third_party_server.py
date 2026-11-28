"""Chapter 28 - Use an MCP server written by someone else.

mcp-server-time is a time and time-zone server published as a Python
package. uvx downloads and runs it, so no install step is needed.
"""

import asyncio
import os

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient

load_dotenv()

# region client
client = MultiServerMCPClient(
    {
        "time": {
            "transport": "stdio",
            "command": "uvx",
            # Pin the exact version you reviewed. An unpinned server can
            # change under you the next time uvx downloads it.
            "args": [
                "mcp-server-time@2026.11.27",
                "--local-timezone",
                "America/Toronto",
            ],
        },
    }
)
# endregion


# region agent
async def main() -> None:
    tools = await client.get_tools()
    # Read what a third-party server tells your model before you use it.
    for t in tools:
        print(f"{t.name}: {t.description}")

    agent = create_agent(
        model=os.environ["MODEL"],
        tools=tools,
        system_prompt="You help Northwind Gadgets staff plan calls with "
        "customers. Use the tools for times. Be brief.",
    )
    result = await agent.ainvoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": "I want to call a customer in Berlin at "
                    "10:00 AM their time tomorrow. What time is that "
                    "for me in Toronto?",
                }
            ]
        }
    )
    print("\n" + result["messages"][-1].text)


asyncio.run(main())
# endregion
