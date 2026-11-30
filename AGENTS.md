
# AGENTS.md

Project guidelines and architectural conventions for AI coding agents and contributors working in this repository.

## Project Overview

This repository is a full-stack chatbot application built with:
- **Backend (`backend/`)**: Python, FastAPI, LangChain, `langchain-groq`, and local RAG (`ChromaDB` + `HuggingFace` embeddings)
- **Frontend (`frontend/`)**: React powered by Vite

## Architecture

- **Two-tier separation**:
  - `frontend/` handles only the user interface, client state, and HTTP/streaming requests to the FastAPI backend.
  - `backend/` owns all LLM orchestration, prompt/chain logic (`langchain` + `langchain-groq`), RAG indexing/retrieval, input validation, and calls to the Groq API.
- **No direct frontend-to-Groq calls**: All model inference requests must go through the backend API so credentials, rate limiting, and prompt logic remain server-side.
- **RAG pipeline & modular boundaries**:
  - Data flows strictly through `backend/docs/` (source `.pdf`, `.docx`, `.txt`, `.md` files) → `backend/rag/` (configuration, document loading/chunking, embedding, vector store, and retrieval) → `backend/chroma_db/` (gitignored local ChromaDB persistence directory).
  - Keep all document parsing, text splitting, embedding, and vector-store logic encapsulated inside `backend/rag/`. Keep FastAPI route handlers (`backend/main.py`) thin and decoupled from ChromaDB or loader internals.

## Directory Structure

```text
.
├── AGENTS.md              # Architecture, conventions, and security rules
├── .gitignore             # Git ignore rules for secrets, venvs, node_modules, builds, chroma_db
├── backend/               # Python + FastAPI + LangChain + langchain-groq service
│   ├── .env.example       # Template for backend and RAG environment variables
│   ├── requirements.txt   # Pinned/declared Python backend & RAG dependencies
│   ├── docs/              # Source knowledge-base documents (.pdf, .docx, .txt, .md)
│   ├── rag/               # Modular RAG package (config, ingestion, vector store, retrieval)
│   └── chroma_db/         # Local persisted Chroma vector store (gitignored, generated)
└── frontend/              # React + Vite web client
```

## Security & Secrets Rules (Strict)

1. **Never expose `GROQ_API_KEY` on the frontend**:
   - Do NOT reference `GROQ_API_KEY` in `frontend/` source code.
   - Do NOT prefix secret keys with `VITE_` (Vite embeds `VITE_*` variables into the public client bundle).
2. **Never commit secrets**:
   - Never commit `.env`, `.env.local`, API keys, tokens, or credentials to version control.
   - Keep `backend/.env.example` strictly as placeholder keys (e.g., `GROQ_API_KEY=`, `GROQ_MODEL=`, plus non-secret RAG defaults).
3. **Validate configuration safely**:
   - Read environment variables only on the backend and fail cleanly with descriptive server-side errors (never echo secret values in logs or HTTP responses).

## RAG Grounding & Citation Rules (Strict)

1. **Ground responses in retrieved context**:
   - When answering with RAG enabled, base knowledge-base claims strictly on the retrieved chunks from `backend/docs/`.
2. **Cite sources accurately**:
   - Include source attributions (such as document filename and page/section metadata when available) for grounded claims.
3. **Never fabricate facts or citations**:
   - Do NOT invent document names, page numbers, quotes, or unsupported facts. If retrieved context is insufficient or empty, state clearly that the knowledge base does not contain enough information.

## Coding Conventions

### Backend (`backend/`)
- Use Python type hints across functions, request/response models, and configuration.
- Use Pydantic models for API request/response schemas and settings validation.
- Keep FastAPI route handlers thin; place LangChain/Groq orchestration and prompt logic in dedicated modules/services.
- Return structured HTTP errors without leaking internal stack traces or secret values.
- Keep dependencies pinned/documented cleanly (e.g., `requirements.txt` or `pyproject.toml`) inside `backend/`.

### Frontend (`frontend/`)
- Use functional React components and hooks with clear separation between UI components and API client helpers.
- Configure the backend base URL via non-secret Vite environment configuration (e.g., `VITE_API_BASE_URL`) or a Vite dev proxy.
- Handle loading, streaming/response, and error states gracefully in the UI.

## Working Guidelines for Agents

- Keep changes scoped to the requested phase or feature; do not add speculative boilerplate outside the current scope.
- Do not modify or remove unrelated documentation or configuration.
- Before wrapping up a task, verify the directory structure, ignore rules, and relevant checks/tests for any code touched.
