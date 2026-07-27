import { createContext, useContext, useState, useEffect, useCallback } from "react";
import { API_BASE } from "../api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const storeTokens = (access, refresh, username) => {
    localStorage.setItem("access_token", access);
    localStorage.setItem("refresh_token", refresh);
    if (username) localStorage.setItem("username", username);
  };

  const clearTokens = () => {
    localStorage.removeItem("access_token");
    localStorage.removeItem("refresh_token");
    localStorage.removeItem("username");
    setUser(null);
  };

  const getAccessToken = () => localStorage.getItem("access_token");

  const refreshToken = useCallback(async () => {
    const refresh = localStorage.getItem("refresh_token");
    if (!refresh) {
      clearTokens();
      return null;
    }
    try {
      const res = await fetch(`${API_BASE}/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refresh }),
      });
      if (!res.ok) throw new Error("Refresh failed");
      const data = await res.json();
      storeTokens(data.access_token, data.refresh_token);
      return data.access_token;
    } catch {
      clearTokens();
      return null;
    }
  }, []);

  const login = async (username, password) => {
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
    storeTokens(data.access_token, data.refresh_token, username);
    setUser({ username });
    return data;
  };

  const register = async (username, email, password) => {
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
    storeTokens(data.access_token, data.refresh_token, username);
    setUser({ username });
    return data;
  };

  const logout = () => {
    clearTokens();
  };

  useEffect(() => {
    const token = getAccessToken();
    if (!token) {
      setLoading(false);
      return;
    }

    try {
      const payload = JSON.parse(atob(token.split(".")[1]));
      const exp = payload.exp * 1000;
      if (Date.now() < exp) {
        setUser({ username: localStorage.getItem("username") || "User" });
        setLoading(false);
        return;
      }
    } catch {
      // malformed token — fall through to refresh attempt
    }

    refreshToken().then((newToken) => {
      if (newToken) {
        setUser({ username: localStorage.getItem("username") || "User" });
      } else {
        clearTokens();
      }
      setLoading(false);
    });
  }, [refreshToken]);

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, getAccessToken, refreshToken }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
