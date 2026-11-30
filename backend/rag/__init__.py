"""RAG module package for knowledge-base configuration, indexing, and retrieval."""

from .config import RagSettings, get_rag_settings
from .ingest import load_and_split, load_documents, split_documents
from .retriever import answer_question, retrieve_context, rewrite_query
from .vectorstore import get_embeddings, get_vectorstore, rebuild_index

__all__ = [
    "RagSettings",
    "answer_question",
    "get_embeddings",
    "get_rag_settings",
    "get_vectorstore",
    "load_and_split",
    "load_documents",
    "rebuild_index",
    "retrieve_context",
    "rewrite_query",
    "split_documents",
]
