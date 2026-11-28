"""Chapter 11 - Prompt templates and chains."""

import os
from typing import Literal

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

load_dotenv()
model = init_chat_model(os.environ["MODEL"])

# region template
# A template is a prompt with {placeholders} filled in at run time.
reply_prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are a support assistant for {store}. "
            "Reply in a {tone} tone, in at most two sentences.",
        ),
        ("human", "{question}"),
    ]
)

filled = reply_prompt.invoke(
    {
        "store": "Northwind Gadgets",
        "tone": "warm",
        "question": "My charger stopped working after a week.",
    }
)
print(filled.to_messages())
# endregion

# region chain
# The | operator joins steps into a chain: template -> model.
chain = reply_prompt | model
reply = chain.invoke(
    {
        "store": "Northwind Gadgets",
        "tone": "warm",
        "question": "My charger stopped working after a week.",
    }
)
print("\n" + reply.text)
# endregion


# region structured
class TicketTriage(BaseModel):
    category: Literal["shipping", "billing", "returns", "product", "other"]
    urgency: Literal["low", "medium", "high"]
    summary: str = Field(description="One short sentence.")


# with_structured_output works the same way for every provider.
triage_chain = ChatPromptTemplate.from_messages(
    [
        ("system", "Classify the customer's support message."),
        ("human", "{message}"),
    ]
) | model.with_structured_output(TicketTriage)
ticket = triage_chain.invoke(
    {"message": "I was charged twice for order ORD-1002!"}
)
print("\n", ticket)
# endregion
