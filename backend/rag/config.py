"""RAG configuration loaded from backend/.env with safe defaults."""

import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, Field, model_validator

DEFAULT_DOCS_DIR = "./docs"
DEFAULT_CHROMA_PERSIST_DIR = "./chroma_db"
DEFAULT_EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
DEFAULT_CHUNK_SIZE = 1000
DEFAULT_CHUNK_OVERLAP = 200
DEFAULT_RAG_TOP_K = 4

BACKEND_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BACKEND_DIR / ".env"


class RagSettings(BaseModel):
    """Validated configuration for document loading, chunking, and retrieval."""

    docs_dir: Path
    chroma_persist_dir: Path
    embedding_model: str = Field(default=DEFAULT_EMBEDDING_MODEL, min_length=1)
    chunk_size: int = Field(default=DEFAULT_CHUNK_SIZE, gt=0)
    chunk_overlap: int = Field(default=DEFAULT_CHUNK_OVERLAP, ge=0)
    rag_top_k: int = Field(default=DEFAULT_RAG_TOP_K, gt=0)

    @model_validator(mode="after")
    def validate_chunk_overlap(self) -> "RagSettings":
        """Ensure chunk overlap is strictly smaller than chunk size."""
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("CHUNK_OVERLAP must be less than CHUNK_SIZE.")
        return self


def _resolve_backend_path(raw_path: str | None, default_path: str) -> Path:
    value = (raw_path or "").strip() or default_path
    candidate = Path(value)
    if candidate.is_absolute():
        return candidate
    return (BACKEND_DIR / candidate).resolve()


def _parse_int_env(var_name: str, default_value: int) -> int:
    raw_value = os.getenv(var_name, "").strip()
    if not raw_value:
        return default_value
    try:
        return int(raw_value)
    except ValueError as exc:
        raise ValueError(f"{var_name} must be an integer.") from exc


def get_rag_settings() -> RagSettings:
    """Load RAG environment variables from backend/.env and return validated settings."""
    load_dotenv(dotenv_path=ENV_PATH, override=False)

    docs_dir = _resolve_backend_path(os.getenv("DOCS_DIR"), DEFAULT_DOCS_DIR)
    chroma_persist_dir = _resolve_backend_path(
        os.getenv("CHROMA_PERSIST_DIR"),
        DEFAULT_CHROMA_PERSIST_DIR,
    )
    embedding_model = os.getenv("EMBEDDING_MODEL", "").strip() or DEFAULT_EMBEDDING_MODEL
    chunk_size = _parse_int_env("CHUNK_SIZE", DEFAULT_CHUNK_SIZE)
    chunk_overlap = _parse_int_env("CHUNK_OVERLAP", DEFAULT_CHUNK_OVERLAP)
    rag_top_k = _parse_int_env("RAG_TOP_K", DEFAULT_RAG_TOP_K)

    return RagSettings(
        docs_dir=docs_dir,
        chroma_persist_dir=chroma_persist_dir,
        embedding_model=embedding_model,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        rag_top_k=rag_top_k,
    )
