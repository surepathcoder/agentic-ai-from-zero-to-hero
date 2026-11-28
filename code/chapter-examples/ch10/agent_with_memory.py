"""Chapter 10 - The Chapter 9 agent, upgraded with:

  * retries for temporary API failures,
  * conversation history across turns (short-term memory),
  * history trimming so the context window never overflows,
  * a small persistent memory file (long-term memory).

Run it:
    uv run python chapter-examples/ch10/agent_with_memory.py
"""

import json
import random
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

# region reuse
# Reuse the data, tools, and run_tool() from Chapter 9.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ch09"))
from mini_agent import (
    MODEL,
    TOOL_DECLARATIONS,
    TOOL_FUNCTIONS,
    run_tool,
)  # noqa: E402

MAX_STEPS = 8
MAX_TURNS_KEPT = 10  # How many user turns of history to send.
MAX_API_ATTEMPTS = 4  # Tries per model call before giving up.
MEMORY_FILE = Path(__file__).with_name("memory.json")
# endregion

# region template
SYSTEM_TEMPLATE = """You are the support agent for Northwind Gadgets.
- Use the tools to look up orders, tracking, and policies. Never guess.
- If a tool returns an error, explain the problem politely.
- When the customer shares a lasting preference or fact about themselves
  (name, preferred contact method, products they own), save it with the
  remember_fact tool.
- Keep answers short and friendly.

What you remember about this customer from earlier sessions:
{memories}"""
# endregion


# region memory
# --------------------------------------------------------------------------
# Long-term memory: facts saved to a JSON file that survive restarts.
# --------------------------------------------------------------------------
def load_memories() -> list[str]:
    if not MEMORY_FILE.exists():
        return []
    try:
        return json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []  # A damaged file should not crash the agent.


def remember_fact(fact: str) -> dict:
    fact = fact.strip()
    if not fact or len(fact) > 200:
        return {"error": "A fact must be between 1 and 200 characters."}
    memories = load_memories()
    if fact not in memories:
        memories.append(fact)
        MEMORY_FILE.write_text(
            json.dumps(memories, indent=2), encoding="utf-8"
        )
    return {"saved": fact, "total_memories": len(memories)}


# endregion


# region register
# Register the new tool alongside the Chapter 9 tools.
TOOL_FUNCTIONS["remember_fact"] = remember_fact
ALL_DECLARATIONS = TOOL_DECLARATIONS + [
    types.FunctionDeclaration(
        name="remember_fact",
        description="Save one short, lasting fact about the customer for "
        "future conversations.",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "fact": {
                    "type": "string",
                    "description": "e.g. 'Name is Alex'",
                }
            },
            "required": ["fact"],
        },
    )
]
# endregion


# region retry
# --------------------------------------------------------------------------
# Reliability: retry temporary errors with exponential backoff.
# --------------------------------------------------------------------------
RETRYABLE_CODES = {
    429,
    500,
    502,
    503,
    504,
}  # Rate limit and server errors.


def generate_with_retry(client, **kwargs) -> types.GenerateContentResponse:
    for attempt in range(1, MAX_API_ATTEMPTS + 1):
        try:
            return client.models.generate_content(**kwargs)
        except errors.APIError as error:
            if (
                error.code not in RETRYABLE_CODES
                or attempt == MAX_API_ATTEMPTS
            ):
                # A permanent problem (e.g. a bad API key), or out of
                # tries: give up.
                raise
            # Wait 1s, 2s, 4s... plus a little randomness ("jitter").
            delay = 2 ** (attempt - 1) + random.uniform(0, 0.5)
            print(f"  (API error {error.code}; retrying in {delay:.1f}s)")
            time.sleep(delay)
    raise RuntimeError("unreachable")


# endregion


# region trim
# --------------------------------------------------------------------------
# Short-term memory: the conversation history, trimmed to fit.
# --------------------------------------------------------------------------
def is_user_text(content: types.Content) -> bool:
    """True for a message the human typed (not a tool result)."""
    return content.role == "user" and any(
        p.text for p in content.parts or []
    )


def trim_history(
    history: list[types.Content], max_turns: int
) -> list[types.Content]:
    """Keep only the last `max_turns` user turns.

    We cut only at the start of a user turn, so a tool call is never
    separated from its result (the API rejects that).
    """
    turn_starts = [i for i, c in enumerate(history) if is_user_text(c)]
    if len(turn_starts) <= max_turns:
        return history
    return history[turn_starts[-max_turns] :]


# endregion


# region agent
class SupportAgent:
    def __init__(self, client: genai.Client, verbose: bool = True):
        self.client = client
        self.verbose = verbose
        self.history: list[types.Content] = []  # Kept between turns.

    def ask(self, question: str) -> str:
        # Rebuild the instructions each turn so new memories are included.
        memories = load_memories()
        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_TEMPLATE.format(
                memories="\n".join(f"- {m}" for m in memories)
                or "(nothing yet)"
            ),
            tools=[types.Tool(function_declarations=ALL_DECLARATIONS)],
        )
        self.history.append(
            types.Content(role="user", parts=[types.Part(text=question)])
        )
        self.history = trim_history(self.history, MAX_TURNS_KEPT)

        for step in range(1, MAX_STEPS + 1):
            try:
                response = generate_with_retry(
                    self.client,
                    model=MODEL,
                    contents=self.history,
                    config=config,
                )
            except errors.APIError as error:
                return (
                    "Sorry, our assistant is unavailable right now "
                    f"({error.code})."
                )

            self.history.append(response.candidates[0].content)
            if not response.function_calls:
                return response.text

            parts = []
            for call in response.function_calls:
                args = dict(call.args or {})
                result = run_tool(call.name, args)
                if self.verbose:
                    print(
                        f"  [step {step}] {call.name}({json.dumps(args)})"
                        f" -> {json.dumps(result)}"
                    )
                parts.append(
                    types.Part(
                        function_response=types.FunctionResponse(
                            id=call.id, name=call.name, response=result
                        )
                    )
                )
            self.history.append(types.Content(role="user", parts=parts))

        return (
            "Sorry, I couldn't finish this request. "
            "Please contact our support team."
        )


# endregion


def main() -> None:
    load_dotenv()
    agent = SupportAgent(genai.Client())
    print("Northwind support agent (with memory). Type 'quit' to stop.\n")
    while (question := input("You: ").strip()).lower() not in {
        "quit",
        "exit",
    }:
        if question:
            print(f"Agent: {agent.ask(question)}\n")


if __name__ == "__main__":
    main()
