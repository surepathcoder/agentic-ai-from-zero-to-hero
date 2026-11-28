# Project 2: Research Agent

A LangGraph research agent: it plans search queries, gathers sources from Wikipedia and arXiv (both free and keyless), writes a structured report with cited findings, checks every citation in code, and rewrites once if citations are invalid. Failed sources are recorded, not fatal.

```bash
cd code/projects/02-research-agent
# Wikipedia requires a User-Agent with your contact details:
# add RESEARCH_USER_AGENT="YourApp/1.0 (https://your-site; you@example.com)" to code/.env
uv run python research_cli.py "your research question"   # writes report.md
uv run pytest -q                                          # offline tests
```

See Chapter 39 of the book.
