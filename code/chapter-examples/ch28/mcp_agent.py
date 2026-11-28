"""Chapter 28 - Give a LangChain agent the tools of an MCP server."""

import asyncio
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient

load_dotenv()

# region client
client = MultiServerMCPClient(
    {
        # Any number of servers, each with a name and how to reach it.
        "clock": {
            "transport": "stdio",
            "command": sys.executable,
            "args": [str(Path(__file__).with_name("clock_server.py"))],
        },
    }
)
# endregion


# region agent
async def main() -> None:
    # Discover the server's tools and turn them into LangChain tools.
    tools = await client.get_tools()
    print("Tools from MCP:", [t.name for t in tools])

    agent = create_agent(
        model=os.environ["MODEL"],
        tools=tools,
        system_prompt="You help Northwind Gadgets staff plan calls with "
        "customers. Use the tools for times. Be brief.",
    )
    # MCP tools are async, so we use the async ainvoke().
    result = await agent.ainvoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": "What time is it right now for a customer "
                    "in Vancouver, and for me in Toronto?",
                }
            ]
        }
    )
    print(result["messages"][-1].text)


asyncio.run(main())
# endregion
