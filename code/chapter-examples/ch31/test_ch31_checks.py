"""Offline tests for the evaluation's code checks. No API key needed."""

from agentic_rag import CitedAnswer
from eval_runner import code_checks

CASE = {
    "found": True,
    "must_include": ["14.99"],
    "acceptable_chunks": ["shipping-policy#1"],
}
CHUNKS = {
    "shipping-policy#1": "Express shipping: 1-2 business days, $14.99."
}


# region tests
def reply(answer, chunk_id, quote, found=True):
    return CitedAnswer(
        answer=answer,
        citations=[{"chunk_id": chunk_id, "quote": quote}],
        found_answer=found,
    )


def test_good_answer_passes_every_check():
    good = reply("Express costs $14.99.", "shipping-policy#1", "$14.99")
    assert all(code_checks(CASE, good, CHUNKS).values())


def test_missing_fact_is_caught():
    vague = reply("Express is fast.", "shipping-policy#1", "$14.99")
    assert code_checks(CASE, vague, CHUNKS)["facts_ok"] is False


def test_wrong_found_flag_is_caught():
    unsure = reply("$14.99", "shipping-policy#1", "$14.99", found=False)
    assert code_checks(CASE, unsure, CHUNKS)["found_ok"] is False


# endregion
