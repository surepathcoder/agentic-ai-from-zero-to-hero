"""Settings, read once from environment variables."""

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
CODE_DIR = PROJECT_DIR.parents[1]
DOCS_DIR = CODE_DIR / "data" / "northwind_docs"


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    model: str = ""
    fallback_model: str = ""
    session_hours: int = 8
    chat_per_minute: int = 10
    secure_cookies: bool = False

    @property
    def db_path(self) -> Path:
        return self.data_dir / "support.db"

    @property
    def checkpoints_path(self) -> Path:
        return self.data_dir / "checkpoints.sqlite"

    @property
    def chroma_dir(self) -> Path:
        return self.data_dir / "chroma"


def load_settings() -> Settings:
    return Settings(
        data_dir=Path(
            os.getenv("SUPPORT_DATA_DIR", str(PROJECT_DIR / "var"))
        ),
        # SUPPORT_MODEL overrides the book's MODEL for this app only.
        model=os.getenv("SUPPORT_MODEL") or os.getenv("MODEL", ""),
        # Used automatically when the main model fails or is rate-limited.
        fallback_model=os.getenv(
            "FALLBACK_MODEL",
            "groq:openai/gpt-oss-120b" if os.getenv("GROQ_API_KEY") else "",
        ),
        session_hours=int(os.getenv("SESSION_HOURS", "8")),
        chat_per_minute=int(os.getenv("CHAT_PER_MINUTE", "10")),
        # Set SECURE_COOKIES=1 when the site is served over HTTPS.
        secure_cookies=os.getenv("SECURE_COOKIES") == "1",
    )
