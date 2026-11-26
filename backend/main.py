"""FastAPI application entrypoint for the Groq + LangChain chatbot backend."""

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

try:
    from .chat_service import MissingApiKeyError, UpstreamChatError, generate_reply
    from .config import Settings, get_settings
    from .schemas import ChatRequest, ChatResponse, HealthResponse
except ImportError:
    from chat_service import MissingApiKeyError, UpstreamChatError, generate_reply
    from config import Settings, get_settings
    from schemas import ChatRequest, ChatResponse, HealthResponse

app = FastAPI(
    title="MyBot Backend",
    version="0.1.0",
    description="FastAPI + LangChain + Groq backend service.",
)

_initial_settings = get_settings()

app.add_middleware(
    CORSMiddleware,
    allow_origins=_initial_settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Verify the backend service is running."""
    return HealthResponse(status="ok")


@app.post("/chat", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    settings: Settings = Depends(get_settings),
) -> ChatResponse:
    """Process a single-turn or multi-turn chat request via LangChain + Groq."""
    try:
        return generate_reply(request=payload, settings=settings)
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
