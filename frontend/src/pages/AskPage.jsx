import { useState, useEffect, useRef } from "react";
import Markdown from "../components/Markdown";
import SourceList from "../components/SourceList";
import { useAsk } from "../services/AskContext";

export default function AskPage() {
  const { messages, loading, sendMessage, clearMessages } = useAsk();
  const [input, setInput] = useState("");
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function handleSubmit(e) {
    e.preventDefault();
    if (!input.trim() || loading) return;
    setInput("");
    await sendMessage(input);
  }

  return (
    <div className="page ask-page">
      <h1>Ask Documentation</h1>

      {messages.length > 0 && (
        <button type="button" className="btn" onClick={clearMessages} style={{ marginBottom: 12 }}>
          Clear Chat
        </button>
      )}

      <div className="chat-box">
        {messages.length === 0 && (
          <div className="empty-chat">
            Ask a question about your indexed documentation.
          </div>
        )}

        {messages.map((msg, i) => (
          <div key={`msg-${i}`} className={`msg ${msg.role}`}>
            <div className="msg-label">{msg.role === "user" ? "You" : "AI"}</div>
            <div className="msg-content">
              {msg.role === "assistant" ? (
                <>
                  <Markdown content={msg.content} sources={msg.sources} />
                  <SourceList sources={msg.sources} />
                </>
              ) : (
                msg.content
              )}
            </div>
          </div>
        ))}

        {loading && (
          <div className="msg assistant">
            <div className="msg-label">AI</div>
            <div className="msg-content thinking">Thinking...</div>
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      <form onSubmit={handleSubmit} className="ask-form">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask a question..."
          disabled={loading}
        />
        <button type="submit" className="btn primary" disabled={loading || !input.trim()}>
          Send
        </button>
      </form>
    </div>
  );
}
