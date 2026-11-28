"""Chapter 6 - The same ideas with Groq's OpenAI-style message format."""

from dotenv import load_dotenv
from groq import Groq

load_dotenv()
client = Groq()

# In this format, the system instruction is simply the first message,
# and every message is a dict with a "role" and "content".
# region messages
messages = [
    {
        "role": "system",
        "content": "You are a friendly assistant. Keep answers short.",
    },
    {"role": "user", "content": "My name is Alex."},
    {"role": "assistant", "content": "Nice to meet you, Alex!"},
    {"role": "user", "content": "What's my name?"},
]

completion = client.chat.completions.create(
    model="openai/gpt-oss-20b",
    messages=messages,
    # The limit includes the model's hidden reasoning tokens.
    max_completion_tokens=500,
)

print(completion.choices[0].message.content)
print(f"Tokens used: {completion.usage.total_tokens}")
# endregion
