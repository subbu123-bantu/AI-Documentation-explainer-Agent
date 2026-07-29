const API_BASE = "/";

let refreshPromise = null;

export function getAccessToken() {
  return localStorage.getItem("access_token");
}

function getRefreshToken() {
  return localStorage.getItem("refresh_token");
}

export function setTokens(access, refresh, username) {
  localStorage.setItem("access_token", access);
  localStorage.setItem("refresh_token", refresh);
  if (username !== undefined) {
    localStorage.setItem("username", String(username));
  }
}

export function clearTokens() {
  localStorage.removeItem("access_token");
  localStorage.removeItem("refresh_token");
  localStorage.removeItem("username");
}

export function getStoredUsername() {
  return localStorage.getItem("username");
}

function isTokenExpired(token) {
  try {
    const payload = JSON.parse(atob(token.split(".")[1]));
    return payload.exp * 1000 < Date.now();
  } catch {
    return true;
  }
}

export async function refreshAccessToken() {
  const refresh = getRefreshToken();
  if (!refresh) {
    clearTokens();
    return null;
  }

  if (refreshPromise) return refreshPromise;

  refreshPromise = (async () => {
    try {
      const res = await fetch(`${API_BASE}/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refresh }),
      });
      if (!res.ok) throw new Error("Refresh failed");
      const data = await res.json();
      setTokens(data.access_token, data.refresh_token);
      return data.access_token;
    } catch {
      clearTokens();
      return null;
    } finally {
      refreshPromise = null;
    }
  })();

  return refreshPromise;
}

export async function ensureValidToken() {
  const token = getAccessToken();
  if (!token) {
    const newToken = await refreshAccessToken();
    return newToken;
  }
  if (isTokenExpired(token)) {
    const newToken = await refreshAccessToken();
    return newToken;
  }
  return token;
}
