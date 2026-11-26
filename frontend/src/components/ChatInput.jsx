import { useRef, useState } from "react";

export default function ChatInput({ onSend, isLoading }) {
  const [text, setText] = useState("");
  const textareaRef = useRef(null);

  const resetHeight = () => {
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
    }
  };

  const handleChange = (event) => {
    setText(event.target.value);
    const el = textareaRef.current;
    if (el) {
      el.style.height = "auto";
      el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
    }
  };

  const submitMessage = () => {
    const trimmed = text.trim();
    if (!trimmed || isLoading) {
      return;
    }
    onSend(trimmed);
    setText("");
    resetHeight();
  };

  const handleSubmit = (event) => {
    event.preventDefault();
    submitMessage();
  };

  const handleKeyDown = (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      submitMessage();
    }
  };

  const isSendDisabled = isLoading || !text.trim();

  return (
    <form className="chat-composer" onSubmit={handleSubmit}>
      <textarea
        ref={textareaRef}
        className="chat-input"
        rows={1}
        value={text}
        onChange={handleChange}
        onKeyDown={handleKeyDown}
        placeholder="Ask something... (Enter to send, Shift+Enter for a new line)"
        aria-label="Chat message"
        disabled={isLoading}
      />
      <button
        type="submit"
        className="send-button"
        disabled={isSendDisabled}
      >
        {isLoading ? "Sending..." : "Send"}
      </button>
    </form>
  );
}
