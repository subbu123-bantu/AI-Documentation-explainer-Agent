import { useState, useRef, useEffect } from "react";
import { askQuestion } from "../api";

export default function AskPage() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [sources, setSources] = useState(null);
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function handleSubmit(e) {
    e.preventDefault();
    if (!input.trim() || loading) return;

    const userMsg = { role: "user", content: input };
    const updated = [...messages, userMsg];
    setMessages(updated);
    setInput("");
    setLoading(true);
    setSources(null);

    try {
      const history = updated.slice(0, -1).map((m) => ({
        role: m.role,
        content: m.content,
      }));
      const data = await askQuestion(input, history);
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: data.answer },
      ]);
      if (data.sources?.length > 0) {
        setSources(data.sources);
      }
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: `Error: ${err.message}` },
      ]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="page ask-page">
      <h1>Ask Documentation</h1>

      <div className="chat-box">
        {messages.length === 0 && (
          <div className="empty-chat">
            Ask a question about your indexed documentation.
          </div>
        )}

        {messages.map((msg, i) => (
          <div key={i} className={`msg ${msg.role}`}>
            <div className="msg-label">{msg.role === "user" ? "You" : "AI"}</div>
            <div className="msg-content">{msg.content}</div>
          </div>
        ))}

        {loading && (
          <div className="msg assistant">
            <div className="msg-label">AI</div>
            <div className="msg-content thinking">Thinking...</div>
          </div>
        )}

        {sources && (
          <div className="sources-box">
            <h3>Sources</h3>
            {sources.map((s, i) => (
              <div key={i} className="source-item">
                <a href={s.url} target="_blank" rel="noreferrer">
                  {s.title}
                </a>
                <span className="source-section">{s.section}</span>
                <p className="source-content">{s.content}</p>
              </div>
            ))}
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
