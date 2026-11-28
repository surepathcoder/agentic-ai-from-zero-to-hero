"""Project 1 - Create the support database and the document index.

Run once:  uv run python support_data.py
"""

import sqlite3
from datetime import date, timedelta
from pathlib import Path

from langchain_chroma import Chroma
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_text_splitters import MarkdownHeaderTextSplitter

HERE = Path(__file__).resolve().parent
DB_PATH = HERE / "support.db"
CHROMA_DIR = HERE / "chroma_support"
DOCS_DIR = HERE.parents[1] / "data" / "northwind_docs"

# region schema
SCHEMA = """
CREATE TABLE orders (
    id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    item TEXT NOT NULL,
    status TEXT NOT NULL,          -- processing | in_transit | delivered
    delivered_on TEXT,             -- ISO date, NULL until delivered
    opened INTEGER NOT NULL DEFAULT 0,
    item_type TEXT NOT NULL        -- headphones | earbuds | charger | bulb
);
CREATE TABLE tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id TEXT NOT NULL,
    order_id TEXT,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""
# endregion


def seed_orders(today: date) -> list[tuple]:
    """Fictional orders, with delivery dates relative to today."""

    def ago(days: int) -> str:
        return (today - timedelta(days=days)).isoformat()

    return [
        ("ORD-1001", "C-100", "Aurora ANC Headphones", "in_transit",
         None, 0, "headphones"),
        ("ORD-1002", "C-100", "VoltMax 65W Charger", "delivered",
         ago(12), 1, "charger"),
        ("ORD-1004", "C-100", "VoltMax 65W Charger", "delivered",
         ago(42), 0, "charger"),
        ("ORD-1005", "C-100", "Pulse In-Ear Earbuds", "delivered",
         ago(5), 1, "earbuds"),
        ("ORD-1003", "C-200", "Lumi Smart Bulb (4-pack)", "processing",
         None, 0, "bulb"),
    ]  # fmt: skip


def create_database(path: Path = DB_PATH, today: date | None = None):
    path.unlink(missing_ok=True)
    with sqlite3.connect(path) as conn:
        conn.executescript(SCHEMA)
        conn.executemany(
            "INSERT INTO orders VALUES (?,?,?,?,?,?,?)",
            seed_orders(today or date.today()),
        )
    return path


def build_index() -> int:
    splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=[("#", "title"), ("##", "section")]
    )
    chunks = []
    for path in sorted(DOCS_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        for i, chunk in enumerate(splitter.split_text(text)):
            chunk.metadata["source"] = path.name
            chunk.id = f"{path.stem}#{i}"
            chunks.append(chunk)
    store = Chroma(
        collection_name="support_docs",
        embedding_function=GoogleGenerativeAIEmbeddings(
            model="gemini-embedding-001", output_dimensionality=768
        ),
        persist_directory=str(CHROMA_DIR),
        collection_configuration={"hnsw": {"space": "cosine"}},
    )
    store.add_documents(chunks, ids=[c.id for c in chunks])
    return len(chunks)


if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv()
    print("Database:", create_database())
    print("Indexed chunks:", build_index())
