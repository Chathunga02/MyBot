"""Application configuration loaded from backend/.env."""

import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, Field

DEFAULT_GROQ_MODEL = "llama-3.1-8b-instant"
DEFAULT_CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

ENV_PATH = Path(__file__).resolve().parent / ".env"


class Settings(BaseModel):
    """Server-side configuration for the Groq chat backend."""

    groq_api_key: str | None = None
    groq_model: str = DEFAULT_GROQ_MODEL
    cors_origins: list[str] = Field(default_factory=lambda: list(DEFAULT_CORS_ORIGINS))


def _parse_cors_origins(raw_origins: str | None) -> list[str]:
    if not raw_origins:
        return list(DEFAULT_CORS_ORIGINS)
    origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]
    return origins or list(DEFAULT_CORS_ORIGINS)


def get_settings() -> Settings:
    """Load environment variables from backend/.env and return validated settings."""
    load_dotenv(dotenv_path=ENV_PATH, override=False)

    api_key = os.getenv("GROQ_API_KEY", "").strip() or None
    model = os.getenv("GROQ_MODEL", "").strip() or DEFAULT_GROQ_MODEL
    cors_origins = _parse_cors_origins(os.getenv("CORS_ORIGINS"))

    return Settings(
        groq_api_key=api_key,
        groq_model=model,
        cors_origins=cors_origins,
    )
