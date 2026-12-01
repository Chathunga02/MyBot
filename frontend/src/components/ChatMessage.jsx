import { useState } from "react";
import ReactMarkdown from "react-markdown";

export default function ChatMessage({ message }) {
  const isUser = message.role === "user";
  const sources = !isUser && Array.isArray(message.sources) ? message.sources : [];
  const [activeSourceIndex, setActiveSourceIndex] = useState(null);

  const activeSource =
    activeSourceIndex !== null ? sources[activeSourceIndex] ?? null : null;

  const handleToggleSource = (index) => {
    setActiveSourceIndex((prev) => (prev === index ? null : index));
  };

  return (
    <div
      className={`message-row ${isUser ? "message-row--user" : "message-row--assistant"}`}
    >
      <div
        className={`message-bubble ${isUser ? "message-bubble--user" : "message-bubble--assistant"}`}
      >
        <div className="message-role">{isUser ? "You" : "Assistant"}</div>
        {isUser ? (
          <div className="message-content message-content--plain">
            {message.content}
          </div>
        ) : (
          <div className="message-content markdown-content">
            <ReactMarkdown>{message.content}</ReactMarkdown>
          </div>
        )}

        {sources.length > 0 && (
          <div className="sources-section">
            <div className="sources-label">Sources</div>
            <div className="sources-pills">
              {sources.map((source, index) => {
                const isActive = activeSourceIndex === index;
                const hasPage = typeof source.page === "number";
                return (
                  <button
                    key={`${source.filename}-${source.page ?? "na"}-${index}`}
                    type="button"
                    className={`source-pill ${isActive ? "source-pill--active" : ""}`}
                    onClick={() => handleToggleSource(index)}
                    aria-expanded={isActive}
                    title={source.snippet || source.filename}
                  >
                    <span className="source-pill__name">{source.filename}</span>
                    {hasPage && (
                      <span className="source-pill__page">p. {source.page}</span>
                    )}
                  </button>
                );
              })}
            </div>

            {activeSource && (
              <div className="source-snippet-card">
                <div className="source-snippet-card__header">
                  <strong>{activeSource.filename}</strong>
                  {typeof activeSource.page === "number" && (
                    <span>Page {activeSource.page}</span>
                  )}
                </div>
                <p className="source-snippet-card__body">
                  {activeSource.snippet || "No excerpt preview available."}
                </p>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
