"""RAG module package for knowledge-base configuration, indexing, and retrieval."""

from importlib import import_module
from typing import Any

from .config import RagSettings, get_rag_settings

_LAZY_EXPORTS: dict[str, tuple[str, str]] = {
    "SUPPORTED_EXTENSIONS": (".ingest", "SUPPORTED_EXTENSIONS"),
    "answer_question": (".retriever", "answer_question"),
    "get_embeddings": (".vectorstore", "get_embeddings"),
    "get_rag_status": (".vectorstore", "get_rag_status"),
    "get_vectorstore": (".vectorstore", "get_vectorstore"),
    "index_file": (".vectorstore", "index_file"),
    "is_supported_extension": (".ingest", "is_supported_extension"),
    "load_and_split": (".ingest", "load_and_split"),
    "load_document": (".ingest", "load_document"),
    "load_documents": (".ingest", "load_documents"),
    "rebuild_index": (".vectorstore", "rebuild_index"),
    "retrieve_context": (".retriever", "retrieve_context"),
    "rewrite_query": (".retriever", "rewrite_query"),
    "split_documents": (".ingest", "split_documents"),
}

__all__ = ["RagSettings", "get_rag_settings", *_LAZY_EXPORTS]


def __getattr__(name: str) -> Any:
    """Lazily resolve submodule exports so `python -m rag.ingest` runs cleanly."""
    target = _LAZY_EXPORTS.get(name)
    if target is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module_name, attr_name = target
    module = import_module(module_name, __name__)
    return getattr(module, attr_name)
