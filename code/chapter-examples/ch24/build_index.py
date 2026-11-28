"""Chapter 24 - Build a persistent Chroma index of the Northwind docs."""

from pathlib import Path

from dotenv import load_dotenv
from knowledge import get_embeddings, load_chunks
from langchain_chroma import Chroma

load_dotenv()
CHROMA_DIR = Path(__file__).resolve().parents[2] / "chroma_db"

# region build
store = Chroma(
    collection_name="northwind_docs",
    embedding_function=get_embeddings(),
    persist_directory=str(CHROMA_DIR),  # Saved to disk, reused later.
    collection_configuration={"hnsw": {"space": "cosine"}},
)
chunks = load_chunks()
# Using IDs makes indexing repeatable: same ID = replaced, not duplicated.
store.add_documents(chunks, ids=[c.id for c in chunks])
print(f"Indexed {len(chunks)} chunks into {CHROMA_DIR.name}/")
print("Stored items:", len(store.get()["ids"]))
# endregion
