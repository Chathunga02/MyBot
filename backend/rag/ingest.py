"""Multi-format document ingestion, metadata normalization, and chunking."""

import logging
from pathlib import Path
from typing import Callable

from langchain_community.document_loaders import Docx2txtLoader, PyPDFLoader, TextLoader
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from .config import RagSettings, get_rag_settings

logger = logging.getLogger(__name__)

LoaderFactory = Callable[[Path], object]

SUPPORTED_LOADERS: dict[str, LoaderFactory] = {
    ".pdf": lambda path: PyPDFLoader(str(path)),
    ".docx": lambda path: Docx2txtLoader(str(path)),
    ".txt": lambda path: TextLoader(str(path), encoding="utf-8"),
    ".md": lambda path: TextLoader(str(path), encoding="utf-8"),
}

IGNORED_FILENAMES = {".gitkeep"}


def _is_ignored_file(file_path: Path, docs_dir: Path) -> bool:
    """Return True for directory placeholders that should not be indexed."""
    if file_path.name in IGNORED_FILENAMES:
        return True
    return file_path == docs_dir / "README.md"


def _normalize_page(raw_page: object, suffix: str) -> int | None:
    """Convert PDF 0-based page numbers to 1-based and return None for non-paginated files."""
    if suffix != ".pdf":
        return None
    if isinstance(raw_page, int) and not isinstance(raw_page, bool) and raw_page >= 0:
        return raw_page + 1
    return None


def _normalize_metadata(doc: Document, file_path: Path, docs_dir: Path) -> Document:
    """Clean chunk metadata for UI-ready citations."""
    relative_path = file_path.relative_to(docs_dir).as_posix()
    suffix = file_path.suffix.lower()

    metadata = dict(doc.metadata)
    metadata["filename"] = file_path.name
    metadata["relative_path"] = relative_path
    metadata["source"] = relative_path
    metadata["page"] = _normalize_page(metadata.get("page"), suffix)

    return Document(page_content=doc.page_content, metadata=metadata)


def load_documents(settings: RagSettings | None = None) -> list[Document]:
    """Recursively load supported documents from DOCS_DIR with normalized metadata."""
    active_settings = settings or get_rag_settings()
    docs_dir = active_settings.docs_dir

    if not docs_dir.exists() or not docs_dir.is_dir():
        logger.warning("Documents directory does not exist: %s", docs_dir)
        return []

    documents: list[Document] = []
    for file_path in sorted(docs_dir.rglob("*")):
        if not file_path.is_file() or _is_ignored_file(file_path, docs_dir):
            continue

        suffix = file_path.suffix.lower()
        loader_factory = SUPPORTED_LOADERS.get(suffix)
        if loader_factory is None:
            logger.warning(
                "Skipping unsupported file format '%s': %s",
                suffix or "<no extension>",
                file_path.relative_to(docs_dir).as_posix(),
            )
            continue

        loader = loader_factory(file_path)
        try:
            loaded = loader.load()
        except Exception as exc:
            logger.warning(
                "Failed to load document '%s': %s",
                file_path.relative_to(docs_dir).as_posix(),
                exc,
            )
            continue
        documents.extend(_normalize_metadata(doc, file_path, docs_dir) for doc in loaded)

    if not documents:
        logger.info("No supported documents found in %s.", docs_dir)

    return documents


def split_documents(
    documents: list[Document],
    settings: RagSettings | None = None,
) -> list[Document]:
    """Split loaded documents into overlapping chunks with start-index metadata."""
    if not documents:
        return []

    active_settings = settings or get_rag_settings()
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=active_settings.chunk_size,
        chunk_overlap=active_settings.chunk_overlap,
        add_start_index=True,
    )
    return splitter.split_documents(documents)


def load_and_split(settings: RagSettings | None = None) -> list[Document]:
    """Load all supported documents from DOCS_DIR and split them into chunks."""
    active_settings = settings or get_rag_settings()
    documents = load_documents(settings=active_settings)
    return split_documents(documents, settings=active_settings)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    rag_settings = get_rag_settings()
    loaded_docs = load_documents(settings=rag_settings)
    chunks = split_documents(loaded_docs, settings=rag_settings)
    source_files = {
        doc.metadata.get("relative_path") or doc.metadata.get("filename")
        for doc in loaded_docs
    }

    print(f"Files loaded: {len(source_files)}")
    print(f"Document sections/pages loaded: {len(loaded_docs)}")
    print(f"Total chunks created: {len(chunks)}")
    if chunks:
        print(f"Sample chunk metadata: {chunks[0].metadata}")
    else:
        print("Sample chunk metadata: None (no chunks created)")
