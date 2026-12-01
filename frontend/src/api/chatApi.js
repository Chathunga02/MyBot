const DEFAULT_API_BASE_URL = "http://localhost:8000";

export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || DEFAULT_API_BASE_URL
).replace(/\/+$/, "");

function formatErrorDetail(detail, fallbackMessage) {
  if (typeof detail === "string" && detail.trim()) {
    return detail;
  }
  if (Array.isArray(detail) && detail.length > 0) {
    const messages = detail
      .map((item) => item?.msg)
      .filter((msg) => typeof msg === "string" && msg.trim());
    if (messages.length > 0) {
      return messages.join(" ");
    }
  }
  return fallbackMessage;
}

async function requestJson(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, options);
  } catch (err) {
    if (err?.name === "AbortError") {
      throw err;
    }
    throw new Error(
      `Unable to reach the backend at ${API_BASE_URL}. Ensure the FastAPI server is running.`
    );
  }

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const fallback = `Request failed with status ${response.status}.`;
    throw new Error(formatErrorDetail(data?.detail, fallback));
  }

  return data;
}

/**
 * Send a chat message and prior conversation history to the FastAPI backend.
 */
export async function sendChatMessage({
  message,
  history = [],
  systemPrompt,
  signal,
}) {
  const payload = {
    message,
    history: history.map(({ role, content }) => ({ role, content })),
  };

  if (typeof systemPrompt === "string" && systemPrompt.trim()) {
    payload.system_prompt = systemPrompt.trim();
  }

  const data = await requestJson("/chat", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
    signal,
  });

  if (!data || typeof data.reply !== "string") {
    throw new Error("Received an unexpected response format from the backend.");
  }

  return {
    reply: data.reply,
    model: typeof data.model === "string" ? data.model : "",
    sources: Array.isArray(data.sources) ? data.sources : [],
  };
}

/**
 * Fetch current Chroma vector store initialization state and indexed document stats.
 */
export async function fetchRagStatus({ signal } = {}) {
  const data = await requestJson("/rag/status", {
    method: "GET",
    signal,
  });

  return {
    initialized: Boolean(data?.initialized),
    totalChunks: Number(data?.total_chunks) || 0,
    indexedFiles: Array.isArray(data?.indexed_files) ? data.indexed_files : [],
  };
}

/**
 * Trigger a full re-index of supported documents in backend/docs/.
 */
export async function ingestDocuments({ signal } = {}) {
  const data = await requestJson("/ingest", {
    method: "POST",
    signal,
  });

  return {
    status: data?.status || "ok",
    filesProcessed: Number(data?.files_processed) || 0,
    chunksCreated: Number(data?.chunks_created) || 0,
  };
}

/**
 * Upload a supported document file to backend/docs/ and index its chunks.
 */
export async function uploadDocument({ file, signal }) {
  const formData = new FormData();
  formData.append("file", file);

  const data = await requestJson("/upload", {
    method: "POST",
    body: formData,
    signal,
  });

  return {
    status: data?.status || "ok",
    filename: typeof data?.filename === "string" ? data.filename : file.name,
    chunksCreated: Number(data?.chunks_created) || 0,
  };
}
