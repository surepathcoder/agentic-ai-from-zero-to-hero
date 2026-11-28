# Chapter 36 - Container image for the Northwind support service.
FROM python:3.13-slim

# Install uv by copying its binary from the official image (pinned).
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_DEV=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app

# 1. Dependencies first: this layer is reused until the lockfile changes.
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-install-project

# 2. Then the code, which changes more often.
COPY chapter-examples ./chapter-examples
COPY data ./data

# 3. Run as an ordinary user, not root.
RUN useradd --create-home appuser
USER appuser

ENV PATH="/app/.venv/bin:$PATH" \
    HOST=0.0.0.0
EXPOSE 8001
CMD ["python", "chapter-examples/ch35/app_prod.py"]
