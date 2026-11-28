"""Chapter 29 - An agent that uses the Northwind MCP server.

uv run python client_agent.py          (starts the server over stdio)
uv run python client_agent.py --http   (server already running with
                                         northwind_mcp_server.py --http)
"""

import asyncio
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient

load_dotenv()
SERVER_FILE = Path(__file__).with_name("northwind_mcp_server.py")

# region connections
STDIO = {
    "transport": "stdio",
    "command": sys.executable,
    "args": [str(SERVER_FILE)],
}
HTTP = {
    "transport": "streamable_http",
    "url": "http://127.0.0.1:8765/mcp",
}
# endregion


# region main
async def main() -> None:
    connection = HTTP if "--http" in sys.argv else STDIO
    client = MultiServerMCPClient({"northwind": connection})

    tools = await client.get_tools()
    print("Tools:", [t.name for t in tools])

    # Prompts live on the server too: fetch the shared reply template.
    messages = await client.get_prompt(
        "northwind",
        "support_reply",
        arguments={
            "customer_message": "My order ORD-1004 arrived but I don't "
            "need the charger. Can I return just the charger?"
        },
    )

    agent = create_agent(model=os.environ["MODEL"], tools=tools)
    result = await agent.ainvoke(
        {"messages": messages}, config={"recursion_limit": 10}
    )
    used = [
        call["name"]
        for m in result["messages"]
        for call in getattr(m, "tool_calls", [])
    ]
    print("Tools used:", used)
    print(result["messages"][-1].text)


asyncio.run(main())
# endregion
