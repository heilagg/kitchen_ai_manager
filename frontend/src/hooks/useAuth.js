import { useCallback, useState } from "react";
import { API_URL } from "./useApi";

export function useAuth() {
  const [access, setAccess] = useState(localStorage.getItem("access") || "");
  const [refresh, setRefresh] = useState(localStorage.getItem("refresh") || "");

  const isLoggedIn = Boolean(access);

  const clearTokens = useCallback(() => {
    localStorage.removeItem("access");
    localStorage.removeItem("refresh");
    setAccess("");
    setRefresh("");
  }, []);

  const register = useCallback(async (payload) => {
    const response = await fetch(`${API_URL}/auth/register`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(error.detail || "Registration failed");
    }
    return response.json();
  }, []);

  const login = useCallback(async (username, password) => {
    const response = await fetch(`${API_URL}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Login failed");

    localStorage.setItem("access", data.access);
    localStorage.setItem("refresh", data.refresh);
    setAccess(data.access);
    setRefresh(data.refresh);
    return data;
  }, []);

  const logout = useCallback(async () => {
    try {
      if (refresh) {
        await fetch(`${API_URL}/auth/logout`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            ...(access ? { Authorization: `Bearer ${access}` } : {}),
          },
          body: JSON.stringify({ refresh }),
        });
      }
    } catch {
      // Logging out locally is enough for this small student project.
    }
    clearTokens();
  }, [access, refresh, clearTokens]);

  return { access, refresh, setAccess, setRefresh, isLoggedIn, login, register, logout, clearTokens };
}
