"""Local HuggingFace embeddings and persistent ChromaDB vector store management."""

from functools import lru_cache
import logging

import chromadb
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings

from .config import RagSettings, get_rag_settings
from .ingest import load_and_split

logger = logging.getLogger(__name__)

COLLECTION_NAME = "rag_docs"


@lru_cache(maxsize=2)
def _load_embeddings(model_name: str) -> HuggingFaceEmbeddings:
    """Load and cache a local HuggingFace embedding model normalized for cosine similarity."""
    return HuggingFaceEmbeddings(
        model_name=model_name,
        encode_kwargs={"normalize_embeddings": True},
    )


def get_embeddings(settings: RagSettings | None = None) -> HuggingFaceEmbeddings:
    """Return local HuggingFace embeddings configured from RagSettings."""
    active_settings = settings or get_rag_settings()
    return _load_embeddings(active_settings.embedding_model)


def get_vectorstore(settings: RagSettings | None = None) -> Chroma:
    """Initialize and return the persistent ChromaDB vector store."""
    active_settings = settings or get_rag_settings()
    active_settings.chroma_persist_dir.mkdir(parents=True, exist_ok=True)

    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=get_embeddings(active_settings),
        persist_directory=str(active_settings.chroma_persist_dir),
        collection_metadata={"hnsw:space": "cosine"},
    )


def _sanitize_document_metadata(doc: Document) -> Document:
    """Drop None metadata values because ChromaDB rejects null metadata entries."""
    cleaned_metadata = {
        key: value
        for key, value in doc.metadata.items()
        if value is not None
    }
    return Document(page_content=doc.page_content, metadata=cleaned_metadata)


def _reset_collection(persist_dir: str) -> None:
    """Delete the existing Chroma collection cleanly if present to remove stale chunks."""
    client = chromadb.PersistentClient(path=persist_dir)
    if any(collection.name == COLLECTION_NAME for collection in client.list_collections()):
        client.delete_collection(name=COLLECTION_NAME)


def rebuild_index(settings: RagSettings | None = None) -> dict[str, int]:
    """Reset the Chroma collection, ingest DOCS_DIR chunks, and return indexing stats."""
    active_settings = settings or get_rag_settings()
    active_settings.chroma_persist_dir.mkdir(parents=True, exist_ok=True)

    _reset_collection(str(active_settings.chroma_persist_dir))
    vectorstore = get_vectorstore(active_settings)

    chunks = load_and_split(settings=active_settings)
    if not chunks:
        logger.info("No document chunks found to index in %s.", active_settings.docs_dir)
        return {"files_processed": 0, "chunks_created": 0}

    sanitized_chunks = [_sanitize_document_metadata(chunk) for chunk in chunks]
    vectorstore.add_documents(sanitized_chunks)

    source_files = {
        chunk.metadata.get("relative_path") or chunk.metadata.get("filename")
        for chunk in chunks
        if chunk.metadata.get("relative_path") or chunk.metadata.get("filename")
    }
    stats = {
        "files_processed": len(source_files),
        "chunks_created": len(sanitized_chunks),
    }
    logger.info(
        "Indexed %d chunk(s) from %d file(s) into %s.",
        stats["chunks_created"],
        stats["files_processed"],
        active_settings.chroma_persist_dir,
    )
    return stats
