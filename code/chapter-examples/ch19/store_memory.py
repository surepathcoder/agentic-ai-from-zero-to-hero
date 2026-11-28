"""Chapter 19 - Long-term memory shared across conversations: the Store."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain.messages import SystemMessage
from langchain.tools import ToolRuntime, tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode
from langgraph.runtime import Runtime
from langgraph.store.memory import InMemoryStore


@dataclass
class UserContext:
    user_id: str


# region tool
@tool(parse_docstring=True)
def save_preference(
    preference: str, runtime: ToolRuntime[UserContext]
) -> str:
    """Save a lasting preference of the customer for future chats.

    Args:
        preference: A short fact, for example 'Prefers email contact'.
    """
    # Namespace = (user, "preferences"): each user has their own space.
    namespace = (runtime.context.user_id, "preferences")
    key = preference.lower()[:50]  # Same text, same key: no duplicates.
    runtime.store.put(namespace, key, {"text": preference})
    return f"Saved: {preference}"


# endregion


# region build
def build_graph(model, checkpointer, store):
    model_with_tools = model.bind_tools([save_preference])

    def call_model(state: MessagesState, runtime: Runtime[UserContext]):
        # Read this user's memories from the store on every call.
        namespace = (runtime.context.user_id, "preferences")
        memories = [
            item.value["text"] for item in runtime.store.search(namespace)
        ]
        system = SystemMessage(
            "You are the Northwind Gadgets assistant. Be brief. When the "
            "customer states a lasting preference, save it with the tool.\n"
            f"Known preferences: {memories or 'none yet'}"
        )
        return {
            "messages": [
                model_with_tools.invoke([system, *state["messages"]])
            ]
        }

    def should_continue(state: MessagesState) -> str:
        return "tools" if state["messages"][-1].tool_calls else END

    builder = StateGraph(MessagesState, context_schema=UserContext)
    builder.add_node("model", call_model)
    builder.add_node("tools", ToolNode([save_preference]))
    builder.add_edge(START, "model")
    builder.add_conditional_edges("model", should_continue, ["tools", END])
    builder.add_edge("tools", "model")
    return builder.compile(checkpointer=checkpointer, store=store)


# endregion

# region run
if __name__ == "__main__":
    load_dotenv()
    store = InMemoryStore()
    graph = build_graph(
        init_chat_model(os.environ["MODEL"]), InMemorySaver(), store
    )

    def chat(user_id: str, thread_id: str, text: str) -> None:
        result = graph.invoke(
            {"messages": [{"role": "user", "content": text}]},
            {
                "configurable": {"thread_id": thread_id},
                "recursion_limit": 8,
            },
            context=UserContext(user_id=user_id),
        )
        answer = result["messages"][-1].text
        print(f"[{user_id}/{thread_id}] {text}\n  -> {answer}")

    chat(
        "alex", "chat-1", "Please always contact me by email, never phone."
    )
    # A new thread for the same user: the memory comes along.
    chat("alex", "chat-2", "How will you contact me about my order?")
    chat("sam", "chat-3", "How will you contact me about my order?")

    print(
        "\nStored for alex:",
        [i.value for i in store.search(("alex", "preferences"))],
    )
# endregion
