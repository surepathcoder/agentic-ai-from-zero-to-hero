"""Chapter 23 - Embeddings: texts with similar meanings are close."""

import math

from dotenv import load_dotenv
from langchain_google_genai import GoogleGenerativeAIEmbeddings

load_dotenv()

# region embed
embeddings = GoogleGenerativeAIEmbeddings(
    model="gemini-embedding-001", output_dimensionality=768
)
sentences = [
    "How long do I have to send an item back?",
    "Items can be returned within 30 days of delivery.",
    "Standard shipping takes 3-5 business days.",
    "The bulbs only work with 2.4 GHz Wi-Fi.",
]
vectors = embeddings.embed_documents(sentences)
print(f"{len(vectors)} vectors of {len(vectors[0])} numbers each")
print(
    "First 5 numbers of the first vector:",
    [round(x, 3) for x in vectors[0][:5]],
)
# endregion


# region cosine
def cosine_similarity(a: list[float], b: list[float]) -> float:
    """1.0 = same direction (same meaning), near 0 = unrelated."""
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    return dot / (norm_a * norm_b)


question = vectors[0]
for sentence, vector in zip(sentences[1:], vectors[1:]):
    print(f"{cosine_similarity(question, vector):.3f}  {sentence}")
# endregion
