"""Chapter 33 - Reliability and cost controls in one place."""

import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import (
    ModelFallbackMiddleware,
    ModelRetryMiddleware,
)
from langchain.chat_models import init_chat_model
from langchain_core.caches import InMemoryCache
from langchain_core.callbacks import get_usage_metadata_callback
from langchain_core.globals import set_llm_cache
from langchain_core.rate_limiters import InMemoryRateLimiter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ch12"))
from budget import enforce_token_budget  # noqa: E402
from northwind_tools import TOOLS  # noqa: E402

load_dotenv()

# region model
# At most one request every 2 seconds, so we stay under free-tier limits.
rate_limiter = InMemoryRateLimiter(requests_per_second=0.5)
model = init_chat_model(
    os.environ["MODEL"],
    timeout=30,  # Give up on a single request after 30 seconds.
    max_retries=2,  # The SDK's own retries for network hiccups.
    rate_limiter=rate_limiter,
)
# endregion

# region cache
set_llm_cache(InMemoryCache())  # Identical requests are answered locally.
for attempt in (1, 2):
    start = time.perf_counter()
    model.invoke("In five words, why do customers like fast shipping?")
    print(f"call {attempt}: {time.perf_counter() - start:.2f}s")
set_llm_cache(None)  # Agents rarely repeat requests exactly; turn it off.
# endregion


# region agent
agent = create_agent(
    # Deliberately broken primary model, to watch the fallback work.
    model="google_genai:gemini-does-not-exist",
    tools=TOOLS,
    system_prompt="You are the Northwind Gadgets support agent. Be brief.",
    middleware=[
        enforce_token_budget,
        ModelRetryMiddleware(max_retries=1),
        ModelFallbackMiddleware("groq:openai/gpt-oss-20b"),
    ],
)
# endregion

# region usage
PRICE_PER_MILLION = {  # Your provider's real prices go here, in USD.
    "input": 0.10,  # Illustrative numbers only.
    "output": 0.40,
}

with get_usage_metadata_callback() as usage:
    result = agent.invoke(
        {"messages": [{"role": "user", "content": "Is ORD-1001 late?"}]},
        config={"recursion_limit": 10},
    )
print("Answer:", result["messages"][-1].text)
for model_name, u in usage.usage_metadata.items():
    cost = (
        u["input_tokens"] * PRICE_PER_MILLION["input"]
        + u["output_tokens"] * PRICE_PER_MILLION["output"]
    ) / 1_000_000
    print(
        f"{model_name}: {u['input_tokens']} in, {u['output_tokens']} out"
        f" -> ${cost:.6f} at the example prices"
    )
# endregion
