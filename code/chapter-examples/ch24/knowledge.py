"""Chapter 24 - Load and chunk the Northwind documents (shared helper).

Chapters 24-26 and Project 1 import load_chunks() from here.
"""

from pathlib import Path

from langchain_core.documents import Document
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_text_splitters import MarkdownHeaderTextSplitter

DOCS_DIR = Path(__file__).resolve().parents[2] / "data" / "northwind_docs"


# region load
def load_chunks(docs_dir: Path = DOCS_DIR) -> list[Document]:
    """Split every Markdown file into one chunk per section."""
    splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=[("#", "title"), ("##", "section")]
    )
    chunks = []
    for path in sorted(docs_dir.glob("*.md")):
        for i, chunk in enumerate(
            splitter.split_text(path.read_text(encoding="utf-8"))
        ):
            chunk.metadata["source"] = path.name
            # A stable, readable ID: re-indexing replaces, never duplicates.
            chunk.id = f"{path.stem}#{i}"
            chunks.append(chunk)
    return chunks


# endregion


# region embeddings
def get_embeddings() -> GoogleGenerativeAIEmbeddings:
    # 768 numbers per text: smaller and cheaper than the 3072 default,
    # and it fits pgvector's index limits in Chapter 25.
    return GoogleGenerativeAIEmbeddings(
        model="gemini-embedding-001", output_dimensionality=768
    )


# endregion
