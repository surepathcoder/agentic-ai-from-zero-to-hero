"""Chapter 11 - One interface for every provider.

Run with the default model from .env, or pass another one:
    uv run python models_and_messages.py
    uv run python models_and_messages.py groq:openai/gpt-oss-20b
"""

import os
import sys

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain.messages import HumanMessage, SystemMessage

load_dotenv()

# region init
# "provider:model" picks both the integration and the model.
model_name = sys.argv[1] if len(sys.argv) > 1 else os.environ["MODEL"]
model = init_chat_model(model_name)
print(f"Using {model_name}\n")
# endregion

# region simple
# The simplest call: a plain string in, an AIMessage out.
reply = model.invoke("In one sentence, what is LangChain?")
print(reply.text)
# endregion

# region messages
# A list of messages: the same roles as in Chapter 6, now
# provider-independent.
messages = [
    SystemMessage(
        "You are a support assistant for Northwind Gadgets. "
        "Answer in one short sentence."
    ),
    HumanMessage("Do you sell wireless chargers?"),
]
reply = model.invoke(messages)
print(reply.text)
print(reply.usage_metadata)  # Same token keys for every provider.
# endregion
