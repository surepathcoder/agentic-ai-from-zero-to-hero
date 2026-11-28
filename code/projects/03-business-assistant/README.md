# Project 3: Multi-Agent Business Assistant

A supervisor agent for Northwind staff. It delegates data questions to an analyst subagent (read-only SQL on PostgreSQL), uses a supplier's MCP server for lead times and purchase orders, enforces permissions by role, requires human approval before purchase orders, and writes every tool call to an audit log.

```bash
cd code/projects/03-business-assistant
docker compose up -d                 # PostgreSQL on port 5435
uv run python business_db.py         # create tables, data, and the read-only role
uv run python business_cli.py manager "Which products are low on stock?"
uv run python business_cli.py manager "Order 20 Lumi Smart Bulb packs"   # asks for approval
uv run python business_cli.py viewer  "Order 20 Lumi Smart Bulb packs"   # not allowed
uv run pytest -q                     # offline tests
```

See Chapter 40 of the book.
