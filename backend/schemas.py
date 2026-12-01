"""Pydantic request and response schemas for the FastAPI endpoints."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class HealthResponse(BaseModel):
    """Response schema for the health check endpoint."""

    status: Literal["ok"] = "ok"


class HistoryMessage(BaseModel):
    """A single prior conversation turn."""

    role: Literal["user", "assistant"]
    content: str

    @field_validator("content")
    @classmethod
    def validate_non_empty_content(cls, value: str) -> str:
        """Ensure history message content is not blank."""
        stripped = value.strip()
        if not stripped:
            raise ValueError("History message content must not be empty.")
        return stripped


class ChatRequest(BaseModel):
    """Request payload for POST /chat."""

    message: str
    history: list[HistoryMessage] = Field(default_factory=list)
    system_prompt: str | None = None

    @field_validator("message")
    @classmethod
    def validate_non_empty_message(cls, value: str) -> str:
        """Ensure the user message is not empty or whitespace-only."""
        stripped = value.strip()
        if not stripped:
            raise ValueError("Message must not be empty.")
        return stripped


class SourceCitation(BaseModel):
    """A retrieved source chunk citation returned alongside a chat reply."""

    filename: str
    page: int | None = None
    snippet: str


class ChatResponse(BaseModel):
    """Response payload for POST /chat."""

    reply: str
    model: str
    sources: list[SourceCitation] = Field(default_factory=list)


class IngestResponse(BaseModel):
    """Response payload for POST /ingest."""

    status: Literal["ok"] = "ok"
    files_processed: int
    chunks_created: int


class UploadResponse(BaseModel):
    """Response payload for POST /upload."""

    status: Literal["ok"] = "ok"
    filename: str
    chunks_created: int


class RagStatusResponse(BaseModel):
    """Response payload for GET /rag/status."""

    initialized: bool
    total_chunks: int
    indexed_files: list[str] = Field(default_factory=list)
