import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    google_api_key: str = os.getenv("GOOGLE_API_KEY", "")
    daily_budget_usd: float = float(os.getenv("DAILY_BUDGET_USD", "10.0"))
    session_budget_usd: float = float(os.getenv("SESSION_BUDGET_USD", "2.0"))
    max_discussions_per_user: int = int(os.getenv("MAX_DISCUSSIONS_PER_USER", "10"))
    database_path: Path = BASE_DIR / "data" / "conversations.db"
    max_output_tokens: int = int(os.getenv("MAX_OUTPUT_TOKENS", "2048"))
    max_context_messages: int = int(os.getenv("MAX_CONTEXT_MESSAGES", "24"))
    mysql_host: str = os.getenv("MYSQL_HOST", "")
    mysql_port: int = int(os.getenv("MYSQL_PORT", "3306"))
    mysql_database: str = os.getenv("MYSQL_DATABASE", "agents_talking")
    mysql_user: str = os.getenv("MYSQL_USER", "agents_app")
    mysql_password: str = os.getenv("MYSQL_PASSWORD", "")
