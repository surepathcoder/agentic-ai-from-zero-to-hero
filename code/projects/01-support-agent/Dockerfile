# Project 1 web app. Build from the code/ folder (compose.yaml does this):
#   docker compose -f projects/01-support-agent/compose.yaml up --build
FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_DEV=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1
WORKDIR /app

# 1. Dependencies first: this layer is reused until the lockfile changes.
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-install-project

# 2. The help documents and the project code.
COPY data/northwind_docs ./data/northwind_docs
COPY projects/01-support-agent ./projects/01-support-agent

# 3. An ordinary user, and a folder for the database (a volume).
RUN useradd --create-home appuser && mkdir /data && chown appuser /data
USER appuser

ENV PATH="/app/.venv/bin:$PATH" \
    HOST=0.0.0.0 \
    PORT=8000 \
    SUPPORT_DATA_DIR=/data
WORKDIR /app/projects/01-support-agent
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/healthz')"
CMD ["python", "-m", "support_web"]
