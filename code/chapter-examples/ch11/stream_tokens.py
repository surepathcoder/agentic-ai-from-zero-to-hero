"""Chapter 11 - Streaming with LangChain."""

import os

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model

load_dotenv()
model = init_chat_model(os.environ["MODEL"])

# region stream
for chunk in model.stream("Give three tips for packing fragile items."):
    print(chunk.text, end="", flush=True)
print()
# endregion
