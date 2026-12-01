"""Local HuggingFace embeddings and persistent ChromaDB vector store management."""

from functools import lru_cache
import logging
from pathlib import Path
from typing import Any

import chromadb
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings

from .config import RagSettings, get_rag_settings
from .ingest import load_and_split, load_document, split_documents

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


def _delete_file_chunks(persist_dir: Path, relative_path: str) -> None:
    """Remove any existing chunks for relative_path when updating an already-indexed file."""
    if not persist_dir.exists():
        return
    client = chromadb.PersistentClient(path=str(persist_dir))
    if not any(collection.name == COLLECTION_NAME for collection in client.list_collections()):
        return
    collection = client.get_collection(name=COLLECTION_NAME)
    collection.delete(where={"relative_path": relative_path})


def index_file(file_path: Path, settings: RagSettings | None = None) -> int:
    """Load, split, and index a single file into Chroma, replacing prior chunks for that path."""
    active_settings = settings or get_rag_settings()
    resolved_file = file_path.resolve()
    resolved_docs = active_settings.docs_dir.resolve()
    relative_path = resolved_file.relative_to(resolved_docs).as_posix()

    documents = load_document(resolved_file, resolved_docs)
    chunks = split_documents(documents, settings=active_settings)

    _delete_file_chunks(active_settings.chroma_persist_dir, relative_path)
    if not chunks:
        return 0

    vectorstore = get_vectorstore(active_settings)
    sanitized_chunks = [_sanitize_document_metadata(chunk) for chunk in chunks]
    vectorstore.add_documents(sanitized_chunks)

    logger.info(
        "Indexed %d chunk(s) from uploaded file '%s'.",
        len(sanitized_chunks),
        relative_path,
    )
    return len(sanitized_chunks)


def get_rag_status(settings: RagSettings | None = None) -> dict[str, Any]:
    """Return Chroma initialization state, total chunks, and deduplicated indexed filenames."""
    active_settings = settings or get_rag_settings()
    persist_dir = active_settings.chroma_persist_dir

    if not persist_dir.exists():
        return {"initialized": False, "total_chunks": 0, "indexed_files": []}

    client = chromadb.PersistentClient(path=str(persist_dir))
    if not any(collection.name == COLLECTION_NAME for collection in client.list_collections()):
        return {"initialized": False, "total_chunks": 0, "indexed_files": []}

    collection = client.get_collection(name=COLLECTION_NAME)
    total_chunks = collection.count()
    if total_chunks == 0:
        return {"initialized": True, "total_chunks": 0, "indexed_files": []}

    records = collection.get(include=["metadatas"])
    filenames: set[str] = set()
    for metadata in records.get("metadatas") or []:
        if not isinstance(metadata, dict):
            continue
        name = metadata.get("filename") or metadata.get("relative_path")
        if isinstance(name, str) and name.strip():
            filenames.add(name.strip())

    return {
        "initialized": True,
        "total_chunks": total_chunks,
        "indexed_files": sorted(filenames),
    }
