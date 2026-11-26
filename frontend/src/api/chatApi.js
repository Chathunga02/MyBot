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

  let response;
  try {
    response = await fetch(`${API_BASE_URL}/chat`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
      signal,
    });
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

  if (!data || typeof data.reply !== "string") {
    throw new Error("Received an unexpected response format from the backend.");
  }

  return {
    reply: data.reply,
    model: typeof data.model === "string" ? data.model : "",
  };
}
