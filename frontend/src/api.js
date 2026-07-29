import { getAccessToken, ensureValidToken, refreshAccessToken, clearTokens } from "./services/token";

export const API_BASE = "/";

async function request(path, options = {}) {
  const headers = { "Content-Type": "application/json", ...options.headers };

  const token = getAccessToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;

  let res = await fetch(`${API_BASE}${path}`, {
    headers,
    ...options,
  });

  if (res.status === 401) {
    const newToken = await refreshAccessToken();
    if (newToken) {
      headers["Authorization"] = `Bearer ${newToken}`;
      res = await fetch(`${API_BASE}${path}`, { headers, ...options });
    } else {
      clearTokens();
      window.location.href = "/login";
      throw new Error("Unauthorized");
    }
  }

  if (!res.ok) {
    const err = await res.text();
    throw new Error(err || `HTTP ${res.status}`);
  }
  return res.json();
}

function buildStreamUrl(basePath, params) {
  const searchParams = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value != null) searchParams.set(key, String(value));
  }
  return `${API_BASE}${basePath}?${searchParams.toString()}`;
}

function startEventSource(endpoint, params, onEvent, onDone, onError) {
  const eventSource = new EventSource(buildStreamUrl(endpoint, params));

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

  eventSource.onerror = (_err) => {
    eventSource.close();
    onError(new Error("Stream connection closed"));
  };

  return () => eventSource.close();
}

function getStreamParams(extra = {}) {
  const token = getAccessToken();
  const params = { ...extra };
  if (token) params.token = token;
  return params;
}

export function crawlWebsiteStream(url, onEvent, onDone, onError) {
  return startEventSource("/crawl/stream", getStreamParams({ url }), onEvent, onDone, onError);
}

export function crawlGitHub(url, token = null) {
  return request("/crawl/github", {
    method: "POST",
    body: JSON.stringify({ url, token }),
  });
}

export function crawlGitHubStream(url, onEvent, onDone, onError, ghToken) {
  const params = getStreamParams({ url });
  if (ghToken) params.gh_token = ghToken;
  return startEventSource("/crawl/github/stream", params, onEvent, onDone, onError);
}

export function crawlPdfStream(url, onEvent, onDone, onError) {
  return startEventSource("/crawl/pdf/stream", getStreamParams({ url }), onEvent, onDone, onError);
}

export async function uploadPdf(file, onProgress) {
  const token = getAccessToken();
  const formData = new FormData();
  formData.append("file", file);

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE}/crawl/pdf/upload`);

    if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);

    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable && onProgress) {
        onProgress(Math.round((e.loaded / e.total) * 100));
      }
    };

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(JSON.parse(xhr.responseText));
      } else if (xhr.status === 401) {
        refreshAccessToken().then((newToken) => {
          if (newToken) {
            xhr.setRequestHeader("Authorization", `Bearer ${newToken}`);
            xhr.send(formData);
          } else {
            clearTokens();
            window.location.href = "/login";
            reject(new Error("Unauthorized"));
          }
        });
      } else {
        reject(new Error(xhr.responseText || `HTTP ${xhr.status}`));
      }
    };

    xhr.onerror = () => reject(new Error("Network error"));
    xhr.send(formData);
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

export function searchDocuments(query) {
  return request("/search", {
    method: "POST",
    body: JSON.stringify({ query }),
  });
}
