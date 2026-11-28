"""Chapter 23 - Splitting documents into chunks. Runs offline."""

from pathlib import Path

from langchain_text_splitters import (
    MarkdownHeaderTextSplitter,
    RecursiveCharacterTextSplitter,
)

DOCS = Path(__file__).resolve().parents[2] / "data" / "northwind_docs"
text = (DOCS / "returns-policy.md").read_text(encoding="utf-8")

# region by_size
# Split by size: chunks of at most 300 characters, overlapping by 50.
by_size = RecursiveCharacterTextSplitter(chunk_size=300, chunk_overlap=50)
size_chunks = by_size.split_text(text)
print(f"By size: {len(size_chunks)} chunks")
print("Chunk 2 starts:", repr(size_chunks[1][:70]))
# endregion

# region by_headers
# Split by structure: one chunk per "##" section, keeping the headings
# as metadata so we always know where a chunk came from.
by_headers = MarkdownHeaderTextSplitter(
    headers_to_split_on=[("#", "document"), ("##", "section")]
)
for chunk in by_headers.split_text(text):
    print(f"\n[{chunk.metadata}] {len(chunk.page_content)} chars")
    print("  " + chunk.page_content[:60] + "...")
# endregion
