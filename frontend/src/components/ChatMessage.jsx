export default function ChatMessage({ message }) {
  const isUser = message.role === "user";

  return (
    <div
      className={`message-row ${isUser ? "message-row--user" : "message-row--assistant"}`}
    >
      <div
        className={`message-bubble ${isUser ? "message-bubble--user" : "message-bubble--assistant"}`}
      >
        <div className="message-role">{isUser ? "You" : "Assistant"}</div>
        <div className="message-content">{message.content}</div>
      </div>
    </div>
  );
}
