"""Offline tests for Chapter 26's citation checker. No API key needed."""

from agentic_rag import CitedAnswer, verify_citations

RETRIEVED = {
    "returns-policy#3": "Return shipping is free for faulty items; for "
    "change-of-mind returns, a $6 return shipping fee is deducted.",
}


# region tests
def cited(chunk_id: str, quote: str) -> CitedAnswer:
    return CitedAnswer(
        answer="...",
        citations=[{"chunk_id": chunk_id, "quote": quote}],
        found_answer=True,
    )


def test_real_quote_passes():
    answer = cited("returns-policy#3", "Return shipping is free for faulty")
    assert verify_citations(answer, RETRIEVED) == []


def test_invented_quote_is_caught():
    answer = cited("returns-policy#3", "Return shipping is always free")
    assert verify_citations(answer, RETRIEVED) == [
        "quote not found in returns-policy#3"
    ]


def test_citing_a_chunk_never_retrieved_is_caught():
    answer = cited("warranty#9", "anything")
    assert verify_citations(answer, RETRIEVED) == [
        "unknown chunk warranty#9"
    ]


# endregion
