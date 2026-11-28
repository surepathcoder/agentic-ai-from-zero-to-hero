# Project 1: Customer Support Agent

A support agent for the fictional Northwind Gadgets store, with RAG over the help documents, verified citations, order lookup with ownership checks, a return-eligibility rule in code, and human escalation.

```bash
cd code/projects/01-support-agent
uv run python support_data.py          # create support.db and the Chroma index (needs GOOGLE_API_KEY)
uv run python support_chat.py --demo   # scripted demo as customer C-100
uv run python support_chat.py          # chat yourself; type "quit" to stop
uv run pytest -q                       # offline tests
```

See Chapter 38 of the book for the walkthrough.
