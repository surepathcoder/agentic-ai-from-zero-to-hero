"""Offline tests for Chapter 22's loop decisions. No API key needed."""

from langgraph.graph import END
from plan_and_execute import more_steps
from reflection import MAX_REVISIONS, next_step


# region tests
def test_reflection_stops_when_approved():
    assert next_step({"approved": True, "revisions": 1}) == END


def test_reflection_gives_up_after_max_revisions():
    state = {"approved": False, "revisions": MAX_REVISIONS + 1}
    assert next_step(state) == END


def test_reflection_revises_when_rejected():
    assert next_step({"approved": False, "revisions": 1}) == "write_draft"


def test_executor_runs_until_every_step_has_a_result():
    plan = ["step 1", "step 2"]
    assert more_steps({"plan": plan, "results": ["r1"]}) == "executor"
    assert (
        more_steps({"plan": plan, "results": ["r1", "r2"]}) == "synthesize"
    )


# endregion
