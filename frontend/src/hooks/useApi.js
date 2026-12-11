import { useCallback } from "react";

export const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

async function refreshAccessToken(refreshToken) {
  try {
    const response = await fetch(`${API_URL}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh: refreshToken }),
    });
    if (!response.ok) return null;
    return response.json();
  } catch {
    return null;
  }
}

// On a 401, attempts one token refresh using the stored refresh token and
// retries the original request once before giving up and logging out.
export function useApi({ access, refresh, setAccess, onLogout }) {
  const api = useCallback(
    async function request(path, options = {}, isRetry = false) {
      const response = await fetch(`${API_URL}${path}`, {
        ...options,
        headers: {
          ...(options.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
          ...(access ? { Authorization: `Bearer ${access}` } : {}),
          ...(options.headers || {}),
        },
      });

      if (response.status === 401 && !isRetry && refresh) {
        const refreshed = await refreshAccessToken(refresh);
        if (refreshed?.access) {
          localStorage.setItem("access", refreshed.access);
          setAccess(refreshed.access);
          return request(
            path,
            { ...options, headers: { ...(options.headers || {}), Authorization: `Bearer ${refreshed.access}` } },
            true
          );
        }
      }

      if (!response.ok) {
        const error = await response.json().catch(() => ({}));
        if (response.status === 401) {
          onLogout();
        }
        throw new Error(error.detail || error.message || "Request failed");
      }

      if (response.status === 204) return null;
      return response.json();
    },
    [access, refresh, setAccess, onLogout]
  );

  return api;
}
