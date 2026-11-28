"""Chapter 12 - Give tools to a model and look at the tool calls."""

import os

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from northwind_tools import TOOLS

load_dotenv()

# region bind
model = init_chat_model(os.environ["MODEL"])
model_with_tools = model.bind_tools(TOOLS)

reply = model_with_tools.invoke(
    "Is order ORD-1001 late? Also, what's your returns policy?"
)
for call in reply.tool_calls:
    print(call["name"], call["args"], call["id"])
# endregion
