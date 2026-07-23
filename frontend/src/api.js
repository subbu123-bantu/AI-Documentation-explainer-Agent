const API_BASE = "http://localhost:8001";

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...options.headers },
    ...options,
  });
  if (!res.ok) {
    const err = await res.text();
    throw new Error(err || `HTTP ${res.status}`);
  }
  return res.json();
}

export function crawlWebsiteStream(url, onEvent, onDone, onError) {
  const eventSource = new EventSource(
    `${API_BASE}/crawl/stream?url=${encodeURIComponent(url)}`
  );

  eventSource.onmessage = (e) => {
    try {
      const event = JSON.parse(e.data);
      if (event.type === "done") {
        eventSource.close();
        onDone(event.results, event.message);
      } else {
        onEvent(event);
      }
    } catch (err) {
      console.error("SSE parse error:", err);
    }
  };

  eventSource.onerror = (err) => {
    eventSource.close();
    onError(err);
  };

  return () => eventSource.close();
}

export function crawlGitHub(url, token = null) {
  return request("/crawl/github", {
    method: "POST",
    body: JSON.stringify({ url, token }),
  });
}

export function listDocuments() {
  return request("/documents");
}

export function getDocument(id) {
  return request(`/documents/${id}`);
}

export function askQuestion(query, history = []) {
  return request("/ask", {
    method: "POST",
    body: JSON.stringify({ query, history }),
  });
}
