"""Chapter 25 - Store and search the Northwind docs in PostgreSQL."""

import asyncio
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain_postgres import Column, PGEngine, PGVectorStore
from langchain_postgres.v2.indexes import HNSWIndex

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ch24"))
from knowledge import get_embeddings, load_chunks  # noqa: E402

load_dotenv()

# region windows
# Windows only: psycopg's async mode can't use Windows' default event
# loop, and PGEngine runs async code internally. Use the selector loop.
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
# endregion

# region connect
# Read the connection string from .env, with the compose.yaml default.
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://northwind:northwind_dev@localhost:5433/northwind",
)
engine = PGEngine.from_connection_string(url=DATABASE_URL)
TABLE = "northwind_docs"
# endregion

# region table
# Create the table once. 768 = our embedding size. "source" and
# "section" become real columns, so we can filter on them quickly.
engine.init_vectorstore_table(
    table_name=TABLE,
    vector_size=768,
    metadata_columns=[Column("source", "TEXT"), Column("section", "TEXT")],
    id_column=Column("langchain_id", "TEXT"),
    overwrite_existing=True,  # Start fresh each time we run this demo.
)
store = PGVectorStore.create_sync(
    engine=engine,
    table_name=TABLE,
    embedding_service=get_embeddings(),
    metadata_columns=["source", "section"],
)
# endregion

# region add
chunks = load_chunks()
store.add_documents(chunks, ids=[c.id for c in chunks])
print(f"Stored {len(chunks)} chunks in table {TABLE}")
# endregion

# region index
# An HNSW index makes search fast on large tables (approximate search).
store.apply_vector_index(HNSWIndex())
print("HNSW index created")
# endregion

# region search
for doc in store.similarity_search("Can I return a smart bulb?", k=2):
    print(f"- {doc.metadata['source']} > {doc.metadata['section']}")

# A metadata filter, applied by the database.
for doc in store.similarity_search(
    "Is water damage covered?", k=2, filter={"source": "warranty.md"}
):
    print(
        f"- [filtered] {doc.metadata['section']}: {doc.page_content[:60]}"
    )
# endregion
