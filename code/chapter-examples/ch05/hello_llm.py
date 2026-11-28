"""Chapter 5 - Your first LLM call (Google Gemini)."""

from dotenv import load_dotenv
from google import genai

# Read GOOGLE_API_KEY (and other settings) from the .env file into the
# environment, so the key never appears in our code.
load_dotenv()

# The client finds GOOGLE_API_KEY in the environment automatically.
client = genai.Client()

response = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents="Explain what an AI agent is in one sentence.",
)

print(response.text)
