"""Chapter 24 - Ask questions across PDF, Word, Excel, CSV, HTML files."""

import os

from dotenv import load_dotenv
from knowledge import get_embeddings
from langchain.chat_models import init_chat_model
from langchain_chroma import Chroma
from langchain_core.prompts import ChatPromptTemplate
from load_files import load_folder

load_dotenv()

# region index
# No persist_directory: an in-memory index, rebuilt on every run.
store = Chroma(
    collection_name="northwind_files",
    embedding_function=get_embeddings(),
    collection_configuration={"hnsw": {"space": "cosine"}},
)
docs = load_folder()
store.add_documents(docs, ids=[d.id for d in docs])
# endregion

model = init_chat_model(os.environ["MODEL"])
prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are the Northwind Gadgets assistant. Answer using ONLY "
            "the context. If it isn't there, say you don't know. "
            "Be brief.\n\nContext:\n{context}",
        ),
        ("human", "{question}"),
    ]
)


# region ask
def cite(doc) -> str:
    """'care-guide.pdf, page 1' or 'business-discounts.xlsx, ... row 4'."""
    where = [
        f"{k} {doc.metadata[k]}"
        for k in ("page", "sheet", "row")
        if k in doc.metadata
    ]
    return ", ".join([doc.metadata["source"], *where])


def ask(question: str) -> None:
    found = store.similarity_search(question, k=3)
    context = "\n\n".join(f"[{cite(d)}] {d.page_content}" for d in found)
    reply = (prompt | model).invoke(
        {"context": context, "question": question}
    )
    print(f"Q: {question}\nA: {reply.text}")
    print("Sources:", [cite(d) for d in found], "\n")


# endregion


# region run
ask("I want 60 chargers for my office. Is there a discount?")
ask("Can I clean my headphone cushions with alcohol wipes?")
ask("Is support open on December 25?")
# endregion
