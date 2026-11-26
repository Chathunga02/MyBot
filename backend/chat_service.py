"""LangChain + Groq orchestration logic for chat completions."""

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_groq import ChatGroq

try:
    from .config import Settings
    from .schemas import ChatRequest, ChatResponse, HistoryMessage
except ImportError:
    from config import Settings
    from schemas import ChatRequest, ChatResponse, HistoryMessage


class MissingApiKeyError(Exception):
    """Raised when GROQ_API_KEY is not configured on the server."""


class UpstreamChatError(Exception):
    """Raised when the upstream Groq/LangChain call fails."""


def build_messages(
    message: str,
    history: list[HistoryMessage],
    system_prompt: str | None = None,
) -> list[BaseMessage]:
    """Convert optional system prompt, history, and current message to LangChain messages."""
    messages: list[BaseMessage] = []

    if system_prompt and system_prompt.strip():
        messages.append(SystemMessage(content=system_prompt.strip()))

    for turn in history:
        if turn.role == "user":
            messages.append(HumanMessage(content=turn.content))
        else:
            messages.append(AIMessage(content=turn.content))

    messages.append(HumanMessage(content=message))
    return messages


def _extract_reply_text(response: BaseMessage) -> str:
    """Normalize LangChain message content to a non-empty string."""
    content = response.content
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
        return "".join(parts)
    return str(content)


def generate_reply(request: ChatRequest, settings: Settings) -> ChatResponse:
    """Invoke ChatGroq with the conversation messages and return the reply."""
    if not settings.groq_api_key:
        raise MissingApiKeyError("GROQ_API_KEY is not configured on the server.")

    messages = build_messages(
        message=request.message,
        history=request.history,
        system_prompt=request.system_prompt,
    )

    try:
        llm = ChatGroq(
            api_key=settings.groq_api_key,
            model=settings.groq_model,
        )
        ai_message = llm.invoke(messages)
        reply_text = _extract_reply_text(ai_message).strip()
        if not reply_text:
            raise UpstreamChatError("Language model returned an empty response.")
    except UpstreamChatError:
        raise
    except Exception as exc:
        raise UpstreamChatError(
            "Failed to generate a response from the language model."
        ) from exc

    return ChatResponse(reply=reply_text, model=settings.groq_model)
