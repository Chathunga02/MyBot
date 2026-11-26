import { useEffect, useRef, useState } from "react";
import { sendChatMessage } from "./api/chatApi.js";
import ChatInput from "./components/ChatInput.jsx";
import ChatMessage from "./components/ChatMessage.jsx";
import "./App.css";

const STARTER_PROMPTS = [
  "Explain how LangChain connects to Groq in 3 bullet points.",
  "Give me 5 quick tips for writing clean FastAPI endpoints.",
  "Help me brainstorm a weekend coding project.",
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

  const bottomRef = useRef(null);
  const abortControllerRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isLoading]);

  useEffect(() => {
    return () => {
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
      const { reply, model } = await sendChatMessage({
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

  const handleClearChat = () => {
    abortControllerRef.current?.abort();
    abortControllerRef.current = null;
    setMessages([]);
    setError(null);
    setIsLoading(false);
  };

  const canClear = messages.length > 0 || Boolean(error) || isLoading;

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
            <span className="chat-subtitle">LangChain + Groq Chat</span>
          )}
        </div>
        <button
          type="button"
          className="clear-button"
          onClick={handleClearChat}
          disabled={!canClear}
        >
          Clear chat
        </button>
      </header>

      <main className="chat-main" aria-live="polite">
        {messages.length === 0 ? (
          <section className="empty-state">
            <h2 className="empty-state__title">Start a conversation</h2>
            <p className="empty-state__description">
              Send a message below to chat with the FastAPI + LangChain + Groq
              backend.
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
      </footer>
    </div>
  );
}
