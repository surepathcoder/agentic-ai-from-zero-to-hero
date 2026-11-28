"""Chapter 28 - Talk to an MCP server directly with the official SDK."""

import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# region params
# How to start the server: run clock_server.py with the same Python,
# as a subprocess that talks over stdin/stdout.
SERVER = StdioServerParameters(
    command=sys.executable,
    args=[str(Path(__file__).with_name("clock_server.py"))],
)
# endregion


# region session
async def main() -> None:
    async with stdio_client(SERVER) as (read, write):
        async with ClientSession(read, write) as session:
            # 1. Handshake: client and server agree on capabilities.
            info = await session.initialize()
            print("Connected to:", info.serverInfo.name)

            # 2. Discovery: what tools does this server offer?
            listing = await session.list_tools()
            for t in listing.tools:
                print(f"tool: {t.name} - {t.description.splitlines()[0]}")
                print(f"  input schema: {t.inputSchema}")

            # 3. Use a tool.
            result = await session.call_tool(
                "current_time", {"timezone": "America/Toronto"}
            )
            print("\nResult:", result.content[0].text)


asyncio.run(main())
# endregion
