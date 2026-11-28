"""Chapter 15 - Production safety nets with built-in middleware."""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import (
    ModelCallLimitMiddleware,
    ModelFallbackMiddleware,
    ModelRetryMiddleware,
    PIIMiddleware,
    ToolCallLimitMiddleware,
    ToolErrorMiddleware,
)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ch12"))
from northwind_tools import TOOLS  # noqa: E402


# region middleware
def tool_error_message(error: Exception, request) -> str:
    # Turn a crashing tool into an error message the model can read.
    return f"The tool failed: {error}. Tell the customer to try later."


def build_agent(model=None, fallback=None):
    middleware = [
        # Redact email addresses before the model ever sees them.
        PIIMiddleware("email", strategy="redact", apply_to_input=True),
        # Retry temporary model failures with exponential backoff.
        ModelRetryMiddleware(max_retries=3),
        # Stop runaway loops: at most 6 model calls and 8 tool calls.
        ModelCallLimitMiddleware(run_limit=6, exit_behavior="end"),
        ToolCallLimitMiddleware(run_limit=8),
        # Report tool crashes to the model instead of stopping the run.
        ToolErrorMiddleware(tool_error_message),
    ]
    if fallback:
        # If the main model keeps failing, try another provider.
        middleware.append(ModelFallbackMiddleware(fallback))
    return create_agent(
        model=model or os.environ["MODEL"],
        tools=TOOLS,
        system_prompt="You are the Northwind Gadgets support agent. "
        "Use tools for facts. Be brief.",
        middleware=middleware,
    )


# endregion

# region run
if __name__ == "__main__":
    load_dotenv()
    agent = build_agent(fallback="groq:openai/gpt-oss-20b")
    result = agent.invoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": "I'm alex@example.com. Is ORD-1001 delayed?",
                }
            ]
        }
    )
    print("What the agent stored:", result["messages"][0].text)
    print("Answer:", result["messages"][-1].text)
# endregion
