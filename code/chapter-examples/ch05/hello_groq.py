"""Chapter 5 - The same first call, using Groq instead of Gemini."""

from dotenv import load_dotenv
from groq import Groq

load_dotenv()

# The client finds GROQ_API_KEY in the environment automatically.
client = Groq()

completion = client.chat.completions.create(
    model="openai/gpt-oss-20b",
    messages=[
        {
            "role": "user",
            "content": "Explain what an AI agent is in one sentence.",
        },
    ],
)

print(completion.choices[0].message.content)
