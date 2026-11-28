# Agentic AI: From Zero to Hero — Source Code

**Start with the [main README](../README.md).** It walks you through setup step by step, lists what each chapter needs, and has a troubleshooting table.

Short version, from this `code/` folder:

```bash
uv sync                     # installs Python 3.13 (if needed) and all packages
cp .env.example .env        # Windows: copy .env.example .env
# edit .env and add your free GOOGLE_API_KEY
uv run python chapter-examples/ch05/check_setup.py
uv run pytest -q            # offline tests, no API key needed
```

- `chapter-examples/` — one folder per chapter, with offline tests
- `projects/` — the three complete projects, each with its own README
- `data/` — fictional sample data (Northwind Gadgets)

## License

The source code is released under the [MIT License](LICENSE). The book's
text is copyright © 2026 Michael Sistoni, all rights reserved.
