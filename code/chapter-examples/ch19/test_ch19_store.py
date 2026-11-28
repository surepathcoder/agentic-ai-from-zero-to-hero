"""Offline tests for Chapter 19's store memory. No API key needed."""

from langchain.messages import AIMessage
from langchain_core.language_models.fake_chat_models import (
    GenericFakeChatModel,
)
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore
from store_memory import UserContext, build_graph


class FakeToolModel(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


# region test
def test_preferences_are_saved_per_user():
    model = FakeToolModel(
        messages=iter(
            [
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "save_preference",
                            "args": {"preference": "Prefers email"},
                            "id": "c1",
                        }
                    ],
                ),
                AIMessage(content="Saved!"),
            ]
        )
    )
    store = InMemoryStore()
    graph = build_graph(model, InMemorySaver(), store)
    graph.invoke(
        {"messages": [{"role": "user", "content": "Email me, please."}]},
        {"configurable": {"thread_id": "t1"}},
        context=UserContext(user_id="alex"),
    )
    saved = [i.value["text"] for i in store.search(("alex", "preferences"))]
    assert saved == ["Prefers email"]
    # Another user's namespace is untouched.
    assert store.search(("sam", "preferences")) == []


# endregion
