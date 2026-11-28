"""Chapter 28 - A tiny MCP server with one tool, to see the protocol work.

You don't run this file yourself: the clients in this folder start it.
"""

from datetime import datetime
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from mcp.server.fastmcp import FastMCP
from pydantic import Field

# region server
mcp = FastMCP("clock", log_level="WARNING")  # Quiet: only warnings.


@mcp.tool()
def current_time(
    timezone: Annotated[
        str, Field(description="IANA timezone, e.g. America/Toronto")
    ],
) -> str:
    """Get the current date and time in a timezone."""
    try:
        now = datetime.now(ZoneInfo(timezone))
    except ZoneInfoNotFoundError:
        return f"Unknown timezone: {timezone}"
    return now.strftime("%A %Y-%m-%d %H:%M %Z")


if __name__ == "__main__":
    mcp.run()  # Default transport: stdio (stdin/stdout).
# endregion
