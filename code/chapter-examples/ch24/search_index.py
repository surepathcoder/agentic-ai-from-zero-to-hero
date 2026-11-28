"""Chapter 24 - Search the Chroma index, with and without filters."""

from pathlib import Path

from dotenv import load_dotenv
from knowledge import get_embeddings
from langchain_chroma import Chroma

load_dotenv()
CHROMA_DIR = Path(__file__).resolve().parents[2] / "chroma_db"

# region open
store = Chroma(
    collection_name="northwind_docs",
    embedding_function=get_embeddings(),
    persist_directory=str(CHROMA_DIR),
)
# endregion

# region search
question = "My headphones won't connect to my phone"
results = store.similarity_search_with_score(question, k=3)
for doc, distance in results:
    # Cosine distance: 0 = identical meaning. Smaller is better.
    print(
        f"{distance:.3f}  {doc.metadata['source']} > "
        f"{doc.metadata.get('section', '')}"
    )
# endregion

# region filter
# Restrict the search with metadata: only the warranty document.
results = store.similarity_search(
    "Is a dropped charger covered?",
    k=2,
    filter={"source": "warranty.md"},
)
for doc in results:
    print(f"\n[{doc.metadata['section']}] {doc.page_content[:90]}...")
# endregion
