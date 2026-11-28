"""Chapter 6 - Streaming: print the answer while it is being generated."""

from dotenv import load_dotenv
from google import genai

load_dotenv()
client = genai.Client()

# region stream
stream = client.models.generate_content_stream(
    model="gemini-3.5-flash-lite",
    contents="Give three short tips for writing a clear support email.",
)

# Each chunk holds the next few tokens. flush=True shows them immediately.
for chunk in stream:
    if chunk.text:
        print(chunk.text, end="", flush=True)
print()
# endregion
