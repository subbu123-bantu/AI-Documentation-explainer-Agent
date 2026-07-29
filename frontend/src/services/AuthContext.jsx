import { createContext, useContext, useState, useEffect, useCallback, useMemo } from "react";
import { API_BASE } from "../api";
import { setTokens, clearTokens, getAccessToken, getStoredUsername, refreshAccessToken } from "../services/token";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const login = useCallback(async (username, password) => {
    const res = await fetch(`${API_BASE}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    });
    if (!res.ok) {
      const err = await res.text();
      throw new Error(err || "Login failed");
    }
    const data = await res.json();
    setTokens(data.access_token, data.refresh_token, username);
    setUser({ username });
    return data;
  }, []);

  const register = useCallback(async (username, email, password) => {
    const res = await fetch(`${API_BASE}/auth/register`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, email, password }),
    });
    if (!res.ok) {
      const err = await res.text();
      throw new Error(err || "Registration failed");
    }
    const data = await res.json();
    setTokens(data.access_token, data.refresh_token, username);
    setUser({ username });
    return data;
  }, []);

  const logout = useCallback(() => {
    clearTokens();
    setUser(null);
  }, []);

  useEffect(() => {
    const token = getAccessToken();
    if (!token) {
      setLoading(false);
      return;
    }

    let cancelled = false;

    (async () => {
      try {
        const payload = JSON.parse(atob(token.split(".")[1]));
        const exp = payload.exp * 1000;
        if (exp > Date.now()) {
          if (!cancelled) {
            setUser({ username: getStoredUsername() || "User" });
            setLoading(false);
          }
          return;
        }
      } catch {
        // malformed payload — fall through to refresh
      }

      const newToken = await refreshAccessToken();
      if (!cancelled) {
        if (newToken) {
          setUser({ username: getStoredUsername() || "User" });
        }
        setLoading(false);
      }
    })();

    return () => { cancelled = true; };
  }, []);

  const value = useMemo(
    () => ({ user, loading, login, register, logout }),
    [user, loading, login, register, logout]
  );

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
