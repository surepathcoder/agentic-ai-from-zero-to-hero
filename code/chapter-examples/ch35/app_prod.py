"""Chapter 35 - The production service: auth, PostgreSQL, Redis, jobs.

Start the databases:  docker compose up -d
Run the service:      uv run python app_prod.py
"""

import asyncio
import os
import secrets
import sys
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import (
    BackgroundTasks,
    Depends,
    FastAPI,
    HTTPException,
    Request,
)
from fastapi.security import APIKeyHeader
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ch14"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ch12"))
from context_agent import (  # noqa: E402
    CustomerContext,
    get_my_order,
    list_my_orders,
)
from northwind_tools import search_policies  # noqa: E402

load_dotenv()
RATE_LIMIT_PER_MINUTE = 10


# region config
def load_api_keys() -> dict[str, str]:
    """API_KEYS in .env looks like: key1:C-100,key2:C-200"""
    pairs = (
        item.split(":") for item in os.getenv("API_KEYS", "").split(",")
    )
    return {key.strip(): customer.strip() for key, customer in pairs if key}


DATABASE_URL = os.getenv(
    "SERVICE_DATABASE_URL",
    "postgresql://northwind:northwind_dev@localhost:5434/northwind",
)
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6380/0")
# endregion


# region agent
def build_agent(model, checkpointer):
    return create_agent(
        model=model,
        tools=[get_my_order, list_my_orders, search_policies],
        system_prompt="You are the Northwind Gadgets support agent. Only "
        "discuss the current customer's own orders. Never mention tool "
        "names. Be brief.",
        context_schema=CustomerContext,
        checkpointer=checkpointer,
    )


# endregion


# region security
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def current_customer(
    request: Request, api_key: str | None = Depends(api_key_header)
) -> str:
    """Authenticate: map the API key to a customer ID, or refuse."""
    for known_key, customer_id in request.app.state.api_keys.items():
        # compare_digest takes the same time whether or not keys match,
        # so attackers can't guess keys by timing the response.
        if api_key and secrets.compare_digest(api_key, known_key):
            return customer_id
    raise HTTPException(
        status_code=401, detail="Invalid or missing API key"
    )


async def rate_limited_customer(
    request: Request, customer_id: str = Depends(current_customer)
) -> str:
    """Allow RATE_LIMIT_PER_MINUTE requests per customer per minute."""
    redis = request.app.state.redis
    window = int(time.time() // 60)  # The current minute.
    key = f"rate:{customer_id}:{window}"
    count = await redis.incr(key)  # Atomic: safe with many servers.
    if count == 1:
        await redis.expire(key, 60)  # Old counters clean themselves up.
    if count > RATE_LIMIT_PER_MINUTE:
        raise HTTPException(status_code=429, detail="Too many requests")
    return customer_id


# endregion


# region models
class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    thread_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")


class JobRequest(BaseModel):
    thread_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")


def thread_config(customer_id: str, thread_id: str) -> dict:
    # The customer ID is part of the real thread ID, so one customer can
    # never read another customer's conversation by guessing its ID.
    return {
        "configurable": {"thread_id": f"{customer_id}:{thread_id}"},
        "recursion_limit": 10,
    }


# endregion


# region jobs
async def summarize_thread(app, job_id, customer_id, thread_id) -> None:
    """A slow task that runs after the response has been sent."""
    redis = app.state.redis
    await redis.hset(f"job:{job_id}", mapping={"status": "running"})
    try:
        state = await app.state.agent.aget_state(
            thread_config(customer_id, thread_id)
        )
        transcript = "\n".join(
            f"{m.type}: {m.text}" for m in state.values.get("messages", [])
        )
        summary = await app.state.summarizer.ainvoke(
            "Summarize this support conversation in two sentences for a "
            f"support manager:\n{transcript or '(empty)'}"
        )
        await redis.hset(
            f"job:{job_id}",
            mapping={"status": "done", "result": summary.text},
        )
    except Exception as error:  # Record failures; never lose them.
        await redis.hset(
            f"job:{job_id}",
            mapping={"status": "failed", "result": str(error)},
        )


# endregion


# region app
def create_app(agent=None, redis=None, summarizer=None, api_keys=None):
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.api_keys = (
            api_keys if api_keys is not None else load_api_keys()
        )
        if agent is not None:  # Tests pass everything in.
            app.state.agent, app.state.redis = agent, redis
            app.state.summarizer = summarizer
            yield
            return
        from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
        from redis.asyncio import Redis

        model = init_chat_model(os.environ["MODEL"], timeout=30)
        app.state.summarizer = model
        app.state.redis = Redis.from_url(REDIS_URL, decode_responses=True)
        async with AsyncPostgresSaver.from_conn_string(
            DATABASE_URL
        ) as saver:
            await saver.setup()  # Creates the checkpoint tables once.
            app.state.agent = build_agent(model, saver)
            yield
        await app.state.redis.aclose()

    app = FastAPI(title="Northwind Support (production)", lifespan=lifespan)

    @app.post("/chat")
    async def chat(
        body: ChatRequest, customer_id: str = Depends(rate_limited_customer)
    ) -> dict:
        result = await app.state.agent.ainvoke(
            {"messages": [{"role": "user", "content": body.message}]},
            thread_config(customer_id, body.thread_id),
            context=CustomerContext(customer_id=customer_id),
        )
        return {
            "thread_id": body.thread_id,
            "answer": result["messages"][-1].text,
        }

    @app.post("/jobs/summary", status_code=202)
    async def start_summary(
        body: JobRequest,
        tasks: BackgroundTasks,
        customer_id: str = Depends(rate_limited_customer),
    ) -> dict:
        job_id = uuid.uuid4().hex
        await app.state.redis.hset(
            f"job:{job_id}",
            mapping={"status": "queued", "owner": customer_id},
        )
        await app.state.redis.expire(f"job:{job_id}", 24 * 3600)
        tasks.add_task(
            summarize_thread, app, job_id, customer_id, body.thread_id
        )
        return {"job_id": job_id, "status": "queued"}

    @app.get("/jobs/{job_id}")
    async def get_job(
        job_id: str, customer_id: str = Depends(current_customer)
    ) -> dict:
        job = await app.state.redis.hgetall(f"job:{job_id}")
        if not job or job.get("owner") != customer_id:
            raise HTTPException(status_code=404, detail="No such job")
        return {
            "job_id": job_id,
            "status": job["status"],
            "result": job.get("result"),
        }

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok"}

    return app


# endregion

# region main
if __name__ == "__main__":
    import uvicorn

    server = uvicorn.Server(
        uvicorn.Config(
            create_app(),
            # Containers must listen on 0.0.0.0 (Chapter 36).
            host=os.getenv("HOST", "127.0.0.1"),
            port=8001,
        )
    )
    if sys.platform == "win32":
        # Windows: psycopg's async mode needs a selector event loop, but
        # uvicorn would create a "Proactor" loop. So we create the loop.
        asyncio.run(server.serve(), loop_factory=asyncio.SelectorEventLoop)
    else:
        asyncio.run(server.serve())
# endregion
