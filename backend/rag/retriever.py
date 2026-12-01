"""Query rewriting, MMR context retrieval, and grounded QA orchestration."""

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from langchain_core.documents import Document
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_groq import ChatGroq

from .config import RagSettings, get_rag_settings
from .vectorstore import get_rag_status, get_vectorstore

try:
    from ..chat_service import MissingApiKeyError, UpstreamChatError, _extract_reply_text
    from ..config import Settings, get_settings
    from ..prompts import QUERY_REWRITE_PROMPT, SYSTEM_PROMPT
except ImportError:
    from chat_service import MissingApiKeyError, UpstreamChatError, _extract_reply_text
    from config import Settings, get_settings
    from prompts import QUERY_REWRITE_PROMPT, SYSTEM_PROMPT

DEFAULT_MMR_FETCH_K = 12
MAX_SNIPPET_CHARS = 240


def _normalize_history_turn(turn: Any) -> tuple[str, str]:
    """Extract (role, content) from a HistoryMessage model or mapping."""
    if isinstance(turn, Mapping):
        role = str(turn.get("role", "user")).strip().lower()
        content = str(turn.get("content", "")).strip()
        return role, content

    role = str(getattr(turn, "role", "user")).strip().lower()
    content = str(getattr(turn, "content", "")).strip()
    return role, content


def _format_history_text(history: Sequence[Any]) -> str:
    """Render conversation history as a compact transcript for query rewriting."""
    lines: list[str] = []
    for turn in history:
        role, content = _normalize_history_turn(turn)
        if not content:
            continue
        speaker = "Assistant" if role == "assistant" else "User"
        lines.append(f"{speaker}: {content}")
    return "\n".join(lines)


def _history_to_messages(history: Sequence[Any]) -> list[BaseMessage]:
    """Convert conversation turns into LangChain chat messages."""
    messages: list[BaseMessage] = []
    for turn in history:
        role, content = _normalize_history_turn(turn)
        if not content:
            continue
        if role == "assistant":
            messages.append(AIMessage(content=content))
        else:
            messages.append(HumanMessage(content=content))
    return messages


def _make_snippet(text: str, max_chars: int = MAX_SNIPPET_CHARS) -> str:
    """Normalize whitespace and truncate chunk text into a UI-ready snippet."""
    normalized = " ".join(text.split())
    if len(normalized) <= max_chars:
        return normalized
    return normalized[: max_chars - 3].rstrip() + "..."


def _extract_source_info(doc: Document) -> tuple[str, int | None]:
    """Extract normalized filename and optional 1-based page number from metadata."""
    raw_filename = doc.metadata.get("filename")
    if isinstance(raw_filename, str) and raw_filename.strip():
        filename = raw_filename.strip()
    else:
        raw_source = str(doc.metadata.get("source") or "").strip()
        filename = Path(raw_source).name if raw_source else "Unknown"

    raw_page = doc.metadata.get("page")
    page = raw_page if isinstance(raw_page, int) and not isinstance(raw_page, bool) else None
    return filename, page


def _format_source_label(index: int, filename: str, page: int | None) -> str:
    """Format a numbered excerpt citation header."""
    if page is not None:
        return f"[{index}] {filename} (Page {page})"
    return f"[{index}] {filename}"


def rewrite_query(
    message: str,
    history: Sequence[Any],
    llm: ChatGroq,
) -> str:
    """Rewrite a follow-up question into a standalone search query when history exists."""
    stripped_message = message.strip()
    history_text = _format_history_text(history)
    if not history_text:
        return stripped_message

    prompt_messages: list[BaseMessage] = [
        SystemMessage(content=QUERY_REWRITE_PROMPT),
        HumanMessage(
            content=(
                f"Conversation history:\n{history_text}\n\n"
                f"Follow-up question: {stripped_message}"
            )
        ),
    ]
    response = llm.invoke(prompt_messages)
    rewritten = _extract_reply_text(response).strip()
    return rewritten or stripped_message


def retrieve_context(
    query: str,
    k: int | None = None,
    settings: RagSettings | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    """Retrieve diverse chunks via MMR and return formatted context plus deduplicated sources."""
    stripped_query = query.strip()
    if not stripped_query:
        return "", []

    active_settings = settings or get_rag_settings()
    rag_status = get_rag_status(active_settings)
    total_chunks = rag_status["total_chunks"]
    if total_chunks == 0:
        return "", []

    requested_k = k if k is not None and k > 0 else active_settings.rag_top_k
    top_k = min(requested_k, total_chunks)
    fetch_k = min(max(DEFAULT_MMR_FETCH_K, top_k), total_chunks)

    vectorstore = get_vectorstore(active_settings)
    retriever = vectorstore.as_retriever(
        search_type="mmr",
        search_kwargs={"k": top_k, "fetch_k": fetch_k},
    )
    docs = retriever.invoke(stripped_query)
    if not docs:
        return "", []

    context_blocks: list[str] = []
    sources: list[dict[str, Any]] = []
    seen_sources: set[tuple[str, int | None]] = set()

    for idx, doc in enumerate(docs, start=1):
        filename, page = _extract_source_info(doc)
        label = _format_source_label(idx, filename, page)
        excerpt = doc.page_content.strip()
        context_blocks.append(f"{label}\n{excerpt}")

        source_key = (filename, page)
        if source_key not in seen_sources:
            seen_sources.add(source_key)
            sources.append(
                {
                    "filename": filename,
                    "page": page,
                    "snippet": _make_snippet(excerpt),
                }
            )

    return "\n\n".join(context_blocks), sources


def answer_question(
    message: str,
    history: Sequence[Any] | None = None,
    *,
    settings: Settings | None = None,
    rag_settings: RagSettings | None = None,
) -> dict[str, Any]:
    """Rewrite follow-ups, retrieve grounded context, and answer via ChatGroq(temperature=0)."""
    stripped_message = message.strip()
    if not stripped_message:
        raise ValueError("Message must not be empty.")

    app_settings = settings or get_settings()
    if not app_settings.groq_api_key:
        raise MissingApiKeyError("GROQ_API_KEY is not configured on the server.")

    active_rag_settings = rag_settings or get_rag_settings()
    rag_status = get_rag_status(active_rag_settings)
    if rag_status["total_chunks"] == 0:
        return {
            "reply": (
                "The local legal knowledge base is currently empty or not yet indexed. "
                "Please upload a supported document (`.pdf`, `.docx`, `.txt`, `.md`) or "
                "click **Reindex Docs** to index files in `backend/docs/` before asking questions."
            ),
            "model": app_settings.groq_model,
            "sources": [],
        }

    prior_history = list(history or [])

    try:
        llm = ChatGroq(
            api_key=app_settings.groq_api_key,
            model=app_settings.groq_model,
            temperature=0,
        )
        standalone_query = rewrite_query(stripped_message, prior_history, llm)
        context, sources = retrieve_context(
            standalone_query,
            k=active_rag_settings.rag_top_k,
            settings=active_rag_settings,
        )

        context_text = (
            context
            if context
            else "No relevant document excerpts were found in the knowledge base."
        )
        messages: list[BaseMessage] = [
            SystemMessage(content=SYSTEM_PROMPT.format(context=context_text)),
            *_history_to_messages(prior_history),
            HumanMessage(content=stripped_message),
        ]

        ai_message = llm.invoke(messages)
        reply_text = _extract_reply_text(ai_message).strip()
        if not reply_text:
            raise UpstreamChatError("Language model returned an empty response.")
    except (MissingApiKeyError, UpstreamChatError):
        raise
    except Exception as exc:
        raise UpstreamChatError(
            "Failed to generate a grounded response from the language model."
        ) from exc

    return {
        "reply": reply_text,
        "model": app_settings.groq_model,
        "sources": sources,
    }
