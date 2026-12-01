"""FastAPI application entrypoint for the Groq + LangChain + RAG chatbot backend."""

from pathlib import Path, PurePosixPath

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware

try:
    from .chat_service import MissingApiKeyError, UpstreamChatError
    from .config import Settings, get_settings
    from .rag.config import RagSettings, get_rag_settings
    from .rag.ingest import IGNORED_FILENAMES, SUPPORTED_EXTENSIONS, is_supported_extension
    from .rag.retriever import answer_question
    from .rag.vectorstore import get_rag_status, index_file, rebuild_index
    from .schemas import (
        ChatRequest,
        ChatResponse,
        HealthResponse,
        IngestResponse,
        RagStatusResponse,
        UploadResponse,
    )
except ImportError:
    from chat_service import MissingApiKeyError, UpstreamChatError
    from config import Settings, get_settings
    from rag.config import RagSettings, get_rag_settings
    from rag.ingest import IGNORED_FILENAMES, SUPPORTED_EXTENSIONS, is_supported_extension
    from rag.retriever import answer_question
    from rag.vectorstore import get_rag_status, index_file, rebuild_index
    from schemas import (
        ChatRequest,
        ChatResponse,
        HealthResponse,
        IngestResponse,
        RagStatusResponse,
        UploadResponse,
    )

app = FastAPI(
    title="MyBot Backend",
    version="0.2.0",
    description="FastAPI + LangChain + Groq + Local RAG backend service.",
)

_initial_settings = get_settings()

app.add_middleware(
    CORSMiddleware,
    allow_origins=_initial_settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _sanitize_upload_filename(raw_filename: str | None) -> str:
    """Validate and normalize an uploaded filename, stripping any directory components."""
    if not raw_filename or "\x00" in raw_filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A valid filename is required.",
        )

    safe_name = PurePosixPath(raw_filename.replace("\\", "/")).name.strip()
    if (
        not safe_name
        or safe_name in {".", ".."}
        or safe_name.startswith(".")
        or safe_name in IGNORED_FILENAMES
        or safe_name.lower() == "readme.md"
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename for knowledge-base upload.",
        )

    if not is_supported_extension(safe_name):
        allowed = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type. Supported extensions: {allowed}.",
        )

    return safe_name


@app.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Verify the backend service is running."""
    return HealthResponse(status="ok")


@app.post("/chat", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    settings: Settings = Depends(get_settings),
    rag_settings: RagSettings = Depends(get_rag_settings),
) -> ChatResponse:
    """Process a single-turn or multi-turn chat request through the local RAG pipeline."""
    try:
        result = answer_question(
            message=payload.message,
            history=payload.history,
            settings=settings,
            rag_settings=rag_settings,
        )
        return ChatResponse(**result)
    except MissingApiKeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except UpstreamChatError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process the RAG chat request.",
        ) from exc


@app.post("/ingest", response_model=IngestResponse)
def ingest_documents(
    rag_settings: RagSettings = Depends(get_rag_settings),
) -> IngestResponse:
    """Rebuild the local Chroma vector index from all supported files in backend/docs/."""
    try:
        summary = rebuild_index(settings=rag_settings)
        return IngestResponse(
            status="ok",
            files_processed=summary["files_processed"],
            chunks_created=summary["chunks_created"],
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to rebuild the document index.",
        ) from exc


@app.post("/upload", response_model=UploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    rag_settings: RagSettings = Depends(get_rag_settings),
) -> UploadResponse:
    """Validate, store, and index an uploaded document into the local knowledge base."""
    safe_name = _sanitize_upload_filename(file.filename)
    content = await file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    docs_dir = rag_settings.docs_dir.resolve()
    docs_dir.mkdir(parents=True, exist_ok=True)
    target_path = (docs_dir / safe_name).resolve()
    if target_path.parent != docs_dir:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid upload destination path.",
        )

    existed_before = target_path.exists()
    previous_bytes = target_path.read_bytes() if existed_before else None

    try:
        target_path.write_bytes(content)
        chunks_created = index_file(target_path, settings=rag_settings)
        if chunks_created == 0:
            raise ValueError("No indexable text could be extracted from the uploaded file.")
    except ValueError as exc:
        if existed_before and previous_bytes is not None:
            target_path.write_bytes(previous_bytes)
        elif not existed_before and target_path.exists():
            target_path.unlink()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        if existed_before and previous_bytes is not None:
            target_path.write_bytes(previous_bytes)
        elif not existed_before and target_path.exists():
            target_path.unlink()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to parse and index the uploaded document.",
        ) from exc
    finally:
        await file.close()

    return UploadResponse(
        status="ok",
        filename=safe_name,
        chunks_created=chunks_created,
    )


@app.get("/rag/status", response_model=RagStatusResponse)
def rag_status(
    rag_settings: RagSettings = Depends(get_rag_settings),
) -> RagStatusResponse:
    """Return Chroma initialization state, indexed chunk count, and indexed filenames."""
    try:
        status_data = get_rag_status(settings=rag_settings)
        return RagStatusResponse(**status_data)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to inspect RAG index status.",
        ) from exc
