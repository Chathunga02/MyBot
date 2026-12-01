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

SUPPORTED_EXTENSIONS = frozenset(SUPPORTED_LOADERS.keys())

IGNORED_FILENAMES = {".gitkeep"}


def is_supported_extension(filename_or_path: str | Path) -> bool:
    """Return True if the given filename or path has a supported document extension."""
    return Path(filename_or_path).suffix.lower() in SUPPORTED_EXTENSIONS


def _is_ignored_file(file_path: Path, docs_dir: Path) -> bool:
    """Return True for directory placeholders that should not be indexed."""
    if file_path.name in IGNORED_FILENAMES:
        return True
    return file_path.resolve() == (docs_dir.resolve() / "README.md")


def _normalize_page(raw_page: object, suffix: str) -> int | None:
    """Convert PDF 0-based page numbers to 1-based and return None for non-paginated files."""
    if suffix != ".pdf":
        return None
    if isinstance(raw_page, int) and not isinstance(raw_page, bool) and raw_page >= 0:
        return raw_page + 1
    return None


def _normalize_metadata(doc: Document, file_path: Path, docs_dir: Path) -> Document:
    """Clean chunk metadata for UI-ready citations."""
    resolved_file = file_path.resolve()
    resolved_docs = docs_dir.resolve()
    relative_path = resolved_file.relative_to(resolved_docs).as_posix()
    suffix = resolved_file.suffix.lower()

    metadata = dict(doc.metadata)
    metadata["filename"] = resolved_file.name
    metadata["relative_path"] = relative_path
    metadata["source"] = relative_path
    metadata["page"] = _normalize_page(metadata.get("page"), suffix)

    return Document(page_content=doc.page_content, metadata=metadata)


def load_document(file_path: Path, docs_dir: Path) -> list[Document]:
    """Load a single supported document and normalize its citation metadata."""
    resolved_file = file_path.resolve()
    if not resolved_file.is_file():
        raise FileNotFoundError(f"Document not found: {resolved_file.name}")

    suffix = resolved_file.suffix.lower()
    loader_factory = SUPPORTED_LOADERS.get(suffix)
    if loader_factory is None:
        raise ValueError(f"Unsupported file format: {suffix or '<no extension>'}")

    loaded = loader_factory(resolved_file).load()
    return [_normalize_metadata(doc, resolved_file, docs_dir) for doc in loaded]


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
        if suffix not in SUPPORTED_LOADERS:
            logger.warning(
                "Skipping unsupported file format '%s': %s",
                suffix or "<no extension>",
                file_path.relative_to(docs_dir).as_posix(),
            )
            continue

        try:
            documents.extend(load_document(file_path, docs_dir))
        except Exception as exc:
            logger.warning(
                "Failed to load document '%s': %s",
                file_path.relative_to(docs_dir).as_posix(),
                exc,
            )
            continue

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
    from .vectorstore import rebuild_index

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    summary = rebuild_index()
    print(f"files_processed: {summary['files_processed']}")
    print(f"chunks_created: {summary['chunks_created']}")
