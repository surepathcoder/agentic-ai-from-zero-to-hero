"""Chapter 32 - A local tracer: record every model and tool call of a run.

No account needed. Events are printed as a tree and saved as JSON lines.
"""

import json
import sys
import time
from pathlib import Path
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler


# region recorder
class TraceRecorder(BaseCallbackHandler):
    """Collects timing, tokens, and errors for model and tool calls."""

    def __init__(self) -> None:
        self.events: list[dict] = []
        self._started: dict[UUID, float] = {}
        self._tool_names: dict[UUID, str] = {}

    # ---- model calls ----
    def on_chat_model_start(self, serialized, messages, *, run_id, **kw):
        self._started[run_id] = time.perf_counter()

    def on_llm_end(self, response, *, run_id, **kw):
        message = response.generations[0][0].message
        usage = getattr(message, "usage_metadata", None) or {}
        calls = [c["name"] for c in getattr(message, "tool_calls", [])]
        self._record(
            run_id,
            kind="model",
            detail=f"tool calls {calls}" if calls else "final answer",
            tokens=usage.get("total_tokens", 0),
        )

    # ---- tool calls ----
    def on_tool_start(self, serialized, input_str, *, run_id, **kw):
        self._started[run_id] = time.perf_counter()
        self._tool_names[run_id] = serialized.get("name", "?")

    def on_tool_end(self, output, *, run_id, **kw):
        name = self._tool_names.pop(run_id, "?")
        self._record(run_id, kind="tool", detail=name, tokens=0)

    def on_tool_error(self, error, *, run_id, **kw):
        name = self._tool_names.pop(run_id, "?")
        self._record(run_id, kind="tool", detail=f"{name} ERROR: {error}")

    # ---- helpers ----
    def _record(self, run_id, kind, detail, tokens=0):
        started = self._started.pop(run_id, time.perf_counter())
        self.events.append(
            {
                "kind": kind,
                "detail": detail,
                "ms": round((time.perf_counter() - started) * 1000),
                "tokens": tokens,
            }
        )


# endregion


# region report
def print_trace(recorder: TraceRecorder) -> None:
    total_ms = sum(e["ms"] for e in recorder.events)
    total_tokens = sum(e["tokens"] for e in recorder.events)
    print("run")
    for event in recorder.events:
        print(
            f" +- {event['kind']:<5} {event['ms']:>6} ms "
            f"{event['tokens']:>5} tok  {event['detail']}"
        )
    print(f" total: {total_ms} ms, {total_tokens} tokens")


def save_trace(recorder: TraceRecorder, path: Path) -> None:
    with path.open("a", encoding="utf-8") as f:
        for event in recorder.events:
            f.write(json.dumps(event) + "\n")


# endregion

# region run
if __name__ == "__main__":
    from dotenv import load_dotenv

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ch13"))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ch12"))
    from langchain_agent import build_agent

    load_dotenv()
    recorder = TraceRecorder()
    build_agent().invoke(
        {"messages": [{"role": "user", "content": "Is ORD-1001 late?"}]},
        config={"callbacks": [recorder], "recursion_limit": 10},
    )
    print_trace(recorder)
    save_trace(recorder, Path(__file__).with_name("traces.jsonl"))
# endregion
