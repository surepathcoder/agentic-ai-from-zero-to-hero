"""Chapter 6 - The SDK's chat helper keeps the history for you."""

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client()

# region chat
chat = client.chats.create(
    model="gemini-3.5-flash-lite",
    config=types.GenerateContentConfig(
        system_instruction="You are a friendly assistant. Be brief."
    ),
)

print(
    chat.send_message(
        "My name is Alex and I like noise-cancelling headphones."
    ).text
)
print(chat.send_message("What's my name, and what do I like?").text)

# The helper stored every message. Underneath, it re-sends them each time.
print(f"\nMessages in history: {len(chat.get_history())}")
# endregion
