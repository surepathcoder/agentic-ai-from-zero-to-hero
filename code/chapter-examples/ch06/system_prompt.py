"""Chapter 6 - System instructions, user messages, and token usage."""

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client()

# The system instruction sets the model's role and rules.
SYSTEM_INSTRUCTION = """You are the support assistant for Northwind Gadgets,
an online store that sells headphones, chargers, and smart-home devices.
Answer in at most three sentences. Be friendly and direct.
If you do not know something about a specific order, say so. Never guess."""

response = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents="Hi! Do you sell wireless chargers?",
    config=types.GenerateContentConfig(
        system_instruction=SYSTEM_INSTRUCTION,
        max_output_tokens=300,  # A safety cap on the length of the answer.
    ),
)

print(response.text)

# Every response reports the tokens used. This is what you pay for.
usage = response.usage_metadata
print(
    f"\nTokens -> prompt: {usage.prompt_token_count}, "
    f"answer: {usage.candidates_token_count}, "
    f"total: {usage.total_token_count}"
)
