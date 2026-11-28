"""Chapter 33 - A token budget guardrail (importable, no side effects)."""

from langchain.agents import AgentState
from langchain.agents.middleware import before_model
from langchain.messages import AIMessage
from langgraph.runtime import Runtime

# region budget
TOKEN_BUDGET = 3000  # Tokens allowed per run before we stop.


def tokens_used(state: AgentState) -> int:
    return sum(
        (m.usage_metadata or {}).get("total_tokens", 0)
        for m in state["messages"]
        if isinstance(m, AIMessage)
    )


@before_model(can_jump_to=["end"])
def enforce_token_budget(state: AgentState, runtime: Runtime):
    if tokens_used(state) > TOKEN_BUDGET:
        notice = AIMessage(
            "Sorry, this request is too large. A person from our team "
            "will follow up."
        )
        return {"messages": [notice], "jump_to": "end"}
    return None


# endregion
