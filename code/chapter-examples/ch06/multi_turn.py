"""Chapter 6 - A multi-turn conversation built by hand.

The model remembers nothing between calls. We keep the conversation in a
list and send the whole list every time.
"""

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client()

MODEL = "gemini-3.5-flash-lite"
CONFIG = types.GenerateContentConfig(
    system_instruction="You are a friendly assistant for Northwind "
    "Gadgets. Keep answers under three sentences."
)


def ask(history: list[types.Content], user_text: str) -> str:
    """Add the user's message, call the model, and record its reply."""
    history.append(
        types.Content(role="user", parts=[types.Part(text=user_text)])
    )
    response = client.models.generate_content(
        model=MODEL, contents=history, config=CONFIG
    )
    # Save the model's reply so the next call includes it.
    history.append(response.candidates[0].content)
    return response.text


def main() -> None:
    history: list[types.Content] = []
    print("Chat with the assistant. Type 'quit' to stop.\n")
    while True:
        user_text = input("You: ").strip()
        if user_text.lower() in {"quit", "exit"}:
            break
        if not user_text:
            continue
        print(f"Assistant: {ask(history, user_text)}\n")
    print(f"(The conversation had {len(history)} messages.)")


if __name__ == "__main__":
    main()
