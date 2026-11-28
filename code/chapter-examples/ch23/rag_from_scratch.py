"""Chapter 23 - Retrieval-augmented generation in about 60 lines.

No vector database: just embeddings, a list, and cosine similarity.
"""

import math
import os
from pathlib import Path

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_text_splitters import MarkdownHeaderTextSplitter

load_dotenv()
DOCS = Path(__file__).resolve().parents[2] / "data" / "northwind_docs"
embeddings = GoogleGenerativeAIEmbeddings(
    model="gemini-embedding-001", output_dimensionality=768
)


def cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (
        math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    )


# region index
# 1. INDEX: split every document into sections and embed each one.
splitter = MarkdownHeaderTextSplitter(
    headers_to_split_on=[("#", "document"), ("##", "section")]
)
chunks = []
for path in sorted(DOCS.glob("*.md")):
    for chunk in splitter.split_text(path.read_text(encoding="utf-8")):
        chunk.metadata["source"] = path.name
        chunks.append(chunk)
vectors = embeddings.embed_documents([c.page_content for c in chunks])
print(
    f"Indexed {len(chunks)} chunks from {len(list(DOCS.glob('*.md')))} "
    "files"
)
# endregion


# region retrieve
# 2. RETRIEVE: embed the question, find the most similar chunks.
def retrieve(question: str, k: int = 3):
    query_vector = embeddings.embed_query(question)
    scored = [
        (cosine_similarity(query_vector, vector), chunk)
        for vector, chunk in zip(vectors, chunks)
    ]
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return scored[:k]


# endregion


# region generate
# 3. AUGMENT + GENERATE: put the chunks in the prompt and ask the model.
model = init_chat_model(os.environ["MODEL"])


def label(chunk) -> str:
    # Where a chunk came from: "file.md > Section".
    return (
        f"{chunk.metadata['source']} > {chunk.metadata.get('section', '')}"
    )


def answer(question: str) -> str:
    results = retrieve(question)
    context = "\n\n".join(
        f"[{label(chunk)}]\n{chunk.page_content}" for _, chunk in results
    )
    for score, chunk in results:
        print(f"  retrieved {score:.3f} {label(chunk)}")
    prompt = (
        "Answer the customer's question using ONLY the context below. "
        "If the context doesn't contain the answer, say you don't know.\n\n"
        f"Context:\n{context}\n\nQuestion: {question}"
    )
    return model.invoke(prompt).text


# endregion

# region run
for question in [
    "Can I return earbuds I already opened?",
    "Do your bulbs work with my 5 GHz router?",
    "Do you sell gaming keyboards?",
]:
    print(f"\nQ: {question}")
    print(f"A: {answer(question)}")
# endregion
