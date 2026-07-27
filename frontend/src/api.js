export const API_BASE = "http://localhost:8001";

function getToken() {
  return localStorage.getItem("access_token");
}

async function request(path, options = {}) {
  const headers = { "Content-Type": "application/json", ...options.headers };
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetch(`${API_BASE}${path}`, {
    headers,
    ...options,
  });
  if (res.status === 401) {
    localStorage.removeItem("access_token");
    localStorage.removeItem("refresh_token");
    window.location.href = "/login";
    throw new Error("Unauthorized");
  }
  if (!res.ok) {
    const err = await res.text();
    throw new Error(err || `HTTP ${res.status}`);
  }
  return res.json();
}

export function crawlWebsiteStream(url, onEvent, onDone, onError) {
  const token = getToken();
  const eventSource = new EventSource(
    `${API_BASE}/crawl/stream?url=${encodeURIComponent(url)}${token ? `&token=${token}` : ""}`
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

export function crawlGitHubStream(url, onEvent, onDone, onError, ghToken) {
  const authToken = getToken();
  let params = `url=${encodeURIComponent(url)}`;
  if (authToken) params += `&token=${authToken}`;
  if (ghToken) params += `&gh_token=${encodeURIComponent(ghToken)}`;

  const eventSource = new EventSource(`${API_BASE}/crawl/github/stream?${params}`);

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

export function crawlPdfStream(url, onEvent, onDone, onError) {
  const token = getToken();
  const eventSource = new EventSource(
    `${API_BASE}/crawl/pdf/stream?url=${encodeURIComponent(url)}${token ? `&token=${token}` : ""}`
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

export async function uploadPdf(file, onProgress) {
  const token = getToken();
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
