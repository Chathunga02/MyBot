import { useEffect, useRef, useState } from "react";
import {
  fetchRagStatus,
  ingestDocuments,
  sendChatMessage,
  uploadDocument,
} from "./api/chatApi.js";
import ChatInput from "./components/ChatInput.jsx";
import ChatMessage from "./components/ChatMessage.jsx";
import "./App.css";

const STARTER_PROMPTS = [
  "Summarize the key legal provisions in the indexed documents.",
  "What statutory penalties or procedures are mentioned in the knowledge base?",
  "List the main rights and obligations covered in the uploaded files.",
];

function createMessageId() {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
}

export default function App() {
  const [messages, setMessages] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const [activeModel, setActiveModel] = useState("");
  const [ragStatus, setRagStatus] = useState(null);
  const [isIngesting, setIsIngesting] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [statusNotice, setStatusNotice] = useState(null);

  const bottomRef = useRef(null);
  const abortControllerRef = useRef(null);
  const fileInputRef = useRef(null);

  const refreshRagStatus = async (signal) => {
    try {
      const nextStatus = await fetchRagStatus({ signal });
      setRagStatus(nextStatus);
    } catch (err) {
      if (err?.name !== "AbortError") {
        setRagStatus(null);
      }
    }
  };

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isLoading]);

  useEffect(() => {
    const controller = new AbortController();
    refreshRagStatus(controller.signal);

    return () => {
      controller.abort();
      abortControllerRef.current?.abort();
    };
  }, []);

  const handleSend = async (rawMessage) => {
    const trimmed = rawMessage.trim();
    if (!trimmed || isLoading) {
      return;
    }

    const history = messages.map(({ role, content }) => ({ role, content }));
    const userMessage = {
      id: createMessageId(),
      role: "user",
      content: trimmed,
    };

    const controller = new AbortController();
    abortControllerRef.current = controller;

    setMessages((prev) => [...prev, userMessage]);
    setError(null);
    setIsLoading(true);

    try {
      const { reply, model, sources } = await sendChatMessage({
        message: trimmed,
        history,
        signal: controller.signal,
      });

      setMessages((prev) => [
        ...prev,
        {
          id: createMessageId(),
          role: "assistant",
          content: reply,
          sources: Array.isArray(sources) ? sources : [],
        },
      ]);

      if (model) {
        setActiveModel(model);
      }
    } catch (err) {
      if (err?.name !== "AbortError") {
        setError(err instanceof Error ? err.message : "Something went wrong.");
      }
    } finally {
      if (abortControllerRef.current === controller) {
        abortControllerRef.current = null;
      }
      setIsLoading(false);
    }
  };

  const handleReindex = async () => {
    if (isIngesting || isUploading) {
      return;
    }

    setIsIngesting(true);
    setStatusNotice(null);

    try {
      const { filesProcessed, chunksCreated } = await ingestDocuments();
      await refreshRagStatus();
      setStatusNotice({
        type: "success",
        text: `Reindex complete: ${filesProcessed} file(s) processed, ${chunksCreated} chunk(s) indexed.`,
      });
    } catch (err) {
      setStatusNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to reindex documents.",
      });
    } finally {
      setIsIngesting(false);
    }
  };

  const handleUploadChange = async (event) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file || isUploading || isIngesting) {
      return;
    }

    setIsUploading(true);
    setStatusNotice(null);

    try {
      const { filename, chunksCreated } = await uploadDocument({ file });
      await refreshRagStatus();
      setStatusNotice({
        type: "success",
        text: `Uploaded "${filename}" (${chunksCreated} chunk(s) indexed).`,
      });
    } catch (err) {
      setStatusNotice({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to upload document.",
      });
    } finally {
      setIsUploading(false);
    }
  };

  const handleClearChat = () => {
    abortControllerRef.current?.abort();
    abortControllerRef.current = null;
    setMessages([]);
    setError(null);
    setIsLoading(false);
  };

  const canClear = messages.length > 0 || Boolean(error) || isLoading;
  const isDocActionBusy = isIngesting || isUploading;

  const ragBadgeText = ragStatus
    ? ragStatus.totalChunks > 0
      ? `${ragStatus.indexedFiles.length} docs · ${ragStatus.totalChunks} chunks`
      : "No docs indexed"
    : null;

  const ragBadgeTitle =
    ragStatus?.indexedFiles?.length > 0
      ? `Indexed files: ${ragStatus.indexedFiles.join(", ")}`
      : "Knowledge base index status";

  return (
    <div className="app-shell">
      <header className="chat-header">
        <div className="chat-header__title-group">
          <h1 className="chat-title">MyBot</h1>
          {activeModel ? (
            <span className="model-badge" title="Active backend model">
              {activeModel}
            </span>
          ) : (
            <span className="chat-subtitle">Legal RAG Assistant</span>
          )}
          {ragBadgeText && (
            <span className="rag-status-badge" title={ragBadgeTitle}>
              {ragBadgeText}
            </span>
          )}
        </div>

        <div className="chat-header__actions">
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.docx,.txt,.md"
            onChange={handleUploadChange}
            hidden
          />
          <button
            type="button"
            className="header-button"
            onClick={() => fileInputRef.current?.click()}
            disabled={isDocActionBusy}
          >
            {isUploading ? "Uploading..." : "Upload Doc"}
          </button>
          <button
            type="button"
            className="header-button"
            onClick={handleReindex}
            disabled={isDocActionBusy}
          >
            {isIngesting ? "Reindexing..." : "Reindex Docs"}
          </button>
          <button
            type="button"
            className="clear-button"
            onClick={handleClearChat}
            disabled={!canClear}
          >
            Clear chat
          </button>
        </div>
      </header>

      {statusNotice && (
        <div
          className={`status-banner ${
            statusNotice.type === "error"
              ? "status-banner--error"
              : "status-banner--success"
          }`}
          role="status"
        >
          <span className="status-banner__text">{statusNotice.text}</span>
          <button
            type="button"
            className="status-banner__dismiss"
            onClick={() => setStatusNotice(null)}
            aria-label="Dismiss notification"
          >
            Dismiss
          </button>
        </div>
      )}

      <main className="chat-main" aria-live="polite">
        {messages.length === 0 ? (
          <section className="empty-state">
            <h2 className="empty-state__title">Legal Knowledge Base Chat</h2>
            <p className="empty-state__description">
              Ask questions grounded in your indexed documents, or upload new
              files using the controls above.
            </p>
            <div className="starter-list">
              {STARTER_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  className="starter-chip"
                  onClick={() => handleSend(prompt)}
                  disabled={isLoading}
                >
                  {prompt}
                </button>
              ))}
            </div>
          </section>
        ) : (
          <div className="message-list">
            {messages.map((message) => (
              <ChatMessage key={message.id} message={message} />
            ))}

            {isLoading && (
              <div className="message-row message-row--assistant">
                <div className="message-bubble message-bubble--assistant message-bubble--loading">
                  <div className="message-role">Assistant</div>
                  <div className="typing-indicator" aria-label="Assistant is thinking">
                    <span>Thinking</span>
                    <span className="typing-dots" aria-hidden="true">
                      <span>.</span>
                      <span>.</span>
                      <span>.</span>
                    </span>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}
        <div ref={bottomRef} />
      </main>

      {error && (
        <div className="error-banner" role="alert">
          <span className="error-banner__text">{error}</span>
          <button
            type="button"
            className="error-banner__dismiss"
            onClick={() => setError(null)}
            aria-label="Dismiss error"
          >
            Dismiss
          </button>
        </div>
      )}

      <footer className="chat-footer">
        <ChatInput onSend={handleSend} isLoading={isLoading} />
        <p className="legal-disclaimer">
          For legal research purposes only. Answers are generated from the local
          legal knowledge base and do not constitute formal legal advice or
          representation.
        </p>
      </footer>
    </div>
  );
}
