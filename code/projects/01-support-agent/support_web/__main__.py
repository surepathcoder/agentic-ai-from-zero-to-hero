"""Run the web app:  uv run python -m support_web"""

import logging
import os

import uvicorn
from dotenv import load_dotenv

from support_web.config import CODE_DIR, load_settings
from support_web.main import create_app

load_dotenv(CODE_DIR / ".env")  # Docker passes the variables instead.
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
)
settings = load_settings()
if not settings.model:
    raise SystemExit("Set MODEL in code/.env, e.g. google_genai:...")
host, port = os.getenv("HOST", "127.0.0.1"), int(os.getenv("PORT", "8000"))
print(f"Northwind Support: http://localhost:{port}")
uvicorn.run(create_app(settings), host=host, port=port)
