import { createContext, useContext, useState, useCallback, useEffect, useRef, useMemo } from "react";
import { askQuestion } from "../api";

const AskContext = createContext(null);

const STORAGE_KEY = "ask_messages";

function sanitizeMessages(raw) {
  if (!Array.isArray(raw)) return [];
  return raw.filter(
    (m) =>
      m &&
      typeof m === "object" &&
      (m.role === "user" || m.role === "assistant") &&
      typeof m.content === "string"
  );
}

function loadMessages() {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    return raw ? sanitizeMessages(JSON.parse(raw)) : [];
  } catch {
    return [];
  }
}

function saveMessages(messages) {
  try {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(sanitizeMessages(messages)));
  } catch { /* ignore */ }
}

let nextId = Date.now();

export function AskProvider({ children }) {
  const [messages, setMessages] = useState(loadMessages);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const abortRef = useRef(null);

  useEffect(() => {
    saveMessages(messages);
  }, [messages]);

  const sendMessage = useCallback(async (text) => {
    if (!text.trim() || loading) return;

    abortRef.current?.abort();
    abortRef.current = null;

    const userMsg = { id: ++nextId, role: "user", content: text };
    setMessages((prev) => [...prev, userMsg]);
    setLoading(true);
    setError("");

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const history = messages.concat(userMsg).slice(0, -1).map((m) => ({
        role: m.role,
        content: m.content,
      }));
      const data = await askQuestion(text, history);
      if (controller.signal.aborted) return;
      setMessages((prev) => [
        ...prev,
        { id: ++nextId, role: "assistant", content: data.answer, sources: data.sources },
      ]);
    } catch (err) {
      if (controller.signal.aborted) return;
      setMessages((prev) => [
        ...prev,
        { id: ++nextId, role: "assistant", content: `Error: ${err.message}` },
      ]);
    } finally {
      if (!controller.signal.aborted) {
        setLoading(false);
      }
    }
  }, [loading, messages]);

  const clearMessages = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    setMessages([]);
    setLoading(false);
    setError("");
  }, []);

  const ctxValue = useMemo(
    () => ({ messages, loading, error, sendMessage, clearMessages }),
    [messages, loading, error, sendMessage, clearMessages]
  );

  return (
    <AskContext.Provider value={ctxValue}>
      {children}
    </AskContext.Provider>
  );
}

export function useAsk() {
  const ctx = useContext(AskContext);
  if (!ctx) throw new Error("useAsk must be used within AskProvider");
  return ctx;
}
