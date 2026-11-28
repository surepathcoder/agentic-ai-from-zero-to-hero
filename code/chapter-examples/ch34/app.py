"""Chapter 34 - Serve the support agent as a web API with FastAPI.

Run:   uv run uvicorn app:app --reload
Docs:  http://127.0.0.1:8000/docs
"""

import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.sse import EventSourceResponse, ServerSentEvent
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ch12"))
from langchain.agents import create_agent  # noqa: E402
from northwind_tools import TOOLS  # noqa: E402

load_dotenv()


# region models
class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    thread_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")


class ChatResponse(BaseModel):
    thread_id: str
    answer: str
    tools_used: list[str]


# endregion


# region agent
def build_agent(model=None):
    return create_agent(
        model=model or os.environ["MODEL"],
        tools=TOOLS,
        system_prompt="You are the Northwind Gadgets support agent. Use "
        "tools for facts. Never guess. Be brief.",
        checkpointer=InMemorySaver(),  # Chapter 35: PostgreSQL instead.
    )


# endregion


# region turn
def tools_used_this_turn(messages) -> list[str]:
    # The result holds the WHOLE thread. Only count tool calls made after
    # the latest user message.
    last_user = max(i for i, m in enumerate(messages) if m.type == "human")
    return [
        call["name"]
        for message in messages[last_user:]
        for call in getattr(message, "tool_calls", [])
    ]


# endregion


# region app
def create_app(agent=None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Runs once at startup: build the agent a single time and share it.
        app.state.agent = agent or build_agent()
        yield  # The app serves requests here; cleanup would follow.

    app = FastAPI(title="Northwind Support Agent", lifespan=lifespan)

    def config_for(request: ChatRequest) -> dict:
        return {
            "configurable": {"thread_id": request.thread_id},
            "recursion_limit": 10,
        }

    # endregion

    # region chat
    @app.post("/chat")
    async def chat(request: ChatRequest) -> ChatResponse:
        result = await app.state.agent.ainvoke(
            {"messages": [{"role": "user", "content": request.message}]},
            config_for(request),
        )
        return ChatResponse(
            thread_id=request.thread_id,
            answer=result["messages"][-1].text,
            tools_used=tools_used_this_turn(result["messages"]),
        )

    # endregion

    # region stream
    @app.post("/chat/stream", response_class=EventSourceResponse)
    async def chat_stream(request: ChatRequest):
        # Each yield becomes one Server-Sent Event, sent immediately.
        async for update in app.state.agent.astream(
            {"messages": [{"role": "user", "content": request.message}]},
            config_for(request),
            stream_mode="updates",
        ):
            for node, changes in update.items():
                last = changes["messages"][-1]
                if node == "model" and last.tool_calls:
                    for call in last.tool_calls:
                        yield ServerSentEvent(
                            event="tool", data={"name": call["name"]}
                        )
                elif node == "model":
                    yield ServerSentEvent(
                        event="answer", data={"text": last.text}
                    )

    # endregion

    # region health
    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok"}

    return app


app = create_app()
# endregion
