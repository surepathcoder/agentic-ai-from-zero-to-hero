"""Appendix B - List the Gemini models your API key can use."""

from dotenv import load_dotenv
from google import genai

load_dotenv()
client = genai.Client()

# region list
for model in client.models.list():
    # Only show models that can generate text (not embeddings, images...).
    if "generateContent" in (model.supported_actions or []):
        print(model.name.removeprefix("models/"))
# endregion
