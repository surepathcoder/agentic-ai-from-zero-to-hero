"""Chapter 6 - A first look at Google's newer Interactions API.

Google now recommends the Interactions API for new Gemini projects.
This book teaches the message-list style (generate_content) because it
shows exactly what is sent to the model, and every other provider and
LangChain work the same way. This file shows the newer style for
comparison only.
"""

from dotenv import load_dotenv
from google import genai

load_dotenv()
client = genai.Client()

# region interaction
interaction = client.interactions.create(
    model="gemini-3.5-flash-lite",
    input="Explain what an AI agent is in one sentence.",
    # By default Google stores interactions on its servers so a later
    # request can continue them. We turn that off for this demo.
    store=False,
)

print(interaction.output_text)
# endregion
