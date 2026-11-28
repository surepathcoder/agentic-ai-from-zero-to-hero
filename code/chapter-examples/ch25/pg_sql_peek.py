"""Chapter 25 - Look inside: the table and a raw vector query in SQL."""

import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ch24"))
from knowledge import get_embeddings  # noqa: E402

load_dotenv()
# psycopg wants a plain postgresql:// URL (no "+psycopg").
url = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://northwind:northwind_dev@localhost:5433/northwind",
).replace("+psycopg", "")

# region peek
with psycopg.connect(url) as conn:
    columns = conn.execute(
        "SELECT column_name, data_type FROM information_schema.columns "
        "WHERE table_name = 'northwind_docs' ORDER BY ordinal_position"
    ).fetchall()
    print("Columns:", columns)

    # <=> is pgvector's cosine-distance operator. Smaller = more similar.
    query_vector = get_embeddings().embed_query("express delivery price")
    rows = conn.execute(
        "SELECT source, section, embedding <=> %s::vector AS distance "
        "FROM northwind_docs ORDER BY distance LIMIT 3",
        (str(query_vector),),
    ).fetchall()
    for source, section, distance in rows:
        print(f"{distance:.3f}  {source} > {section}")
# endregion
