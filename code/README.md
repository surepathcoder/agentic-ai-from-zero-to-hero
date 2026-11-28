# Agentic AI: From Zero to Hero — Source Code

Companion code and sample data for the book. This repository contains the
source code and materials needed to run the examples. It does not include a
book PDF; the book is published separately through Amazon KDP.

## What's here

- `chapter-examples/` — examples organized by chapter, including offline tests
- `projects/` — three complete agent projects, each with its own README
- `data/` — fictional sample data used by the examples
- `pyproject.toml` and `uv.lock` — Python dependencies and reproducible setup
- `Dockerfile` and `compose.yaml` — container setup for applicable examples

## Set up

Requires Python 3.13 and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
cp .env.example .env
```

Add your provider keys to `.env` only if you want to run examples that call a
hosted model. Never commit `.env`; `.env.example` is safe to share.

Run the offline checks with:

```bash
uv run pytest
```

To explore an example, open its chapter folder under `chapter-examples/`.
The complete projects have setup and run instructions in their respective
`projects/*/README.md` files.
