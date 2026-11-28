"""Chapter 24 - A RAG chain: retriever -> prompt -> model, with sources."""

import os
from pathlib import Path

from dotenv import load_dotenv
from knowledge import get_embeddings
from langchain.chat_models import init_chat_model
from langchain_chroma import Chroma
from langchain_core.prompts import ChatPromptTemplate

load_dotenv()
CHROMA_DIR = Path(__file__).resolve().parents[2] / "chroma_db"

store = Chroma(
    collection_name="northwind_docs",
    embedding_function=get_embeddings(),
    persist_directory=str(CHROMA_DIR),
)
model = init_chat_model(os.environ["MODEL"])

# region chain
# A retriever is a simple "question in, documents out" interface.
retriever = store.as_retriever(search_kwargs={"k": 3})

prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are the Northwind Gadgets assistant. Answer using ONLY "
            "the context. If it isn't there, say you don't know. "
            "Be brief.\n\n"
            "Context:\n{context}",
        ),
        ("human", "{question}"),
    ]
)


def format_docs(docs) -> str:
    return "\n\n".join(
        f"[{d.metadata['source']}] {d.page_content}" for d in docs
    )


def ask(question: str) -> None:
    docs = retriever.invoke(question)
    reply = (prompt | model).invoke(
        {"context": format_docs(docs), "question": question}
    )
    sources = sorted({d.metadata["source"] for d in docs})
    print(f"Q: {question}\nA: {reply.text}\nSources: {sources}\n")


# endregion


# region run
ask("How much does express shipping cost, and how fast is it?")
ask("What happens if my package is lost?")
# endregion
