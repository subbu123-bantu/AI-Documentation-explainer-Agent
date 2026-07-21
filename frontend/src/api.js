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

export function crawlWebsite(url, usePlaywright = false) {
  return request("/crawl", {
    method: "POST",
    body: JSON.stringify({ url, use_playwright: usePlaywright }),
  });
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
