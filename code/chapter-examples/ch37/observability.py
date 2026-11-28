"""Chapter 37 - Logs, request IDs, and metrics for any FastAPI service."""

import json
import logging
import time
import uuid
from collections import Counter

from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse


# region logging
class JsonFormatter(logging.Formatter):
    """One JSON object per log line: easy for log tools to search."""

    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "message": record.getMessage(),
        }
        # Add any extra structured data passed with the log call.
        entry.update(getattr(record, "fields", {}))
        return json.dumps(entry)


def get_logger() -> logging.Logger:
    logger = logging.getLogger("northwind")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger


# endregion


# region instrument
def instrument(app: FastAPI) -> FastAPI:
    """Add request IDs, access logs, and a /metrics endpoint to an app."""
    logger = get_logger()
    requests_total: Counter = Counter()  # (path, status) -> count
    latency_ms_sum: Counter = Counter()  # path -> total milliseconds

    @app.middleware("http")
    async def observe(request: Request, call_next):
        # Reuse the caller's request ID, or create one. It ties together
        # every log line (and trace) of one request.
        request_id = request.headers.get("X-Request-ID", uuid.uuid4().hex)
        start = time.perf_counter()
        response = await call_next(request)
        ms = round((time.perf_counter() - start) * 1000)

        path = request.url.path
        requests_total[(path, response.status_code)] += 1
        latency_ms_sum[path] += ms
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "request",
            extra={
                "fields": {
                    "request_id": request_id,
                    "method": request.method,
                    "path": path,
                    "status": response.status_code,
                    "ms": ms,
                }
            },
        )
        return response

    @app.get("/metrics", response_class=PlainTextResponse)
    async def metrics() -> str:
        # Prometheus text format: one "name{labels} value" per line.
        lines = [
            f'http_requests_total{{path="{p}",status="{s}"}} {n}'
            for (p, s), n in sorted(requests_total.items())
        ]
        lines += [
            f'http_request_ms_sum{{path="{p}"}} {total}'
            for p, total in sorted(latency_ms_sum.items())
        ]
        return "\n".join(lines) + "\n"

    return app


# endregion
