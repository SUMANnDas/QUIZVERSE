import type { AuthTokenResponse } from "../types";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

const TOKEN_STORAGE_KEY = "qv_access_token";
const REFRESH_STORAGE_KEY = "qv_refresh_token";
const CSRF_STORAGE_KEY = "qv_csrf_token";

export function getAccessToken(): string | null {
  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setAuthTokens(tokens: { access_token: string; refresh_token: string; csrf_token: string }) {
  localStorage.setItem(TOKEN_STORAGE_KEY, tokens.access_token);
  localStorage.setItem(REFRESH_STORAGE_KEY, tokens.refresh_token);
  localStorage.setItem(CSRF_STORAGE_KEY, tokens.csrf_token);
}

export function clearAuthTokens() {
  localStorage.removeItem(TOKEN_STORAGE_KEY);
  localStorage.removeItem(REFRESH_STORAGE_KEY);
  localStorage.removeItem(CSRF_STORAGE_KEY);
}

export class ApiError extends Error {
  status: number;
  detail: unknown;

  constructor(status: number, message: string, detail?: unknown) {
    super(message);
    this.status = status;
    this.detail = detail;
  }
}

let refreshPromise: Promise<string | null> | null = null;

async function attemptTokenRefresh(): Promise<string | null> {
  const refreshToken = localStorage.getItem(REFRESH_STORAGE_KEY);
  if (!refreshToken) return null;
  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const res = await fetch(`${API_BASE}/auth/refresh`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRF-Token": localStorage.getItem(CSRF_STORAGE_KEY) || "",
          },
          credentials: "include",
          body: JSON.stringify({ refresh_token: refreshToken }),
        });
        if (!res.ok) {
          clearAuthTokens();
          return null;
        }
        const data: AuthTokenResponse = await res.json();
        setAuthTokens(data);
        return data.access_token;
      } catch {
        clearAuthTokens();
        return null;
      } finally {
        refreshPromise = null;
      }
    })();
  }
  return refreshPromise;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit & { skipAuth?: boolean; isFormData?: boolean } = {}
): Promise<T> {
  const { skipAuth = false, isFormData = false, headers: customHeaders, ...rest } = options;
  const headers: Record<string, string> = {
    ...(isFormData ? {} : { "Content-Type": "application/json" }),
    ...(customHeaders as Record<string, string>),
  };

  if (!skipAuth) {
    const token = getAccessToken();
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
  }

  let response = await fetch(`${API_BASE}${path}`, {
    ...rest,
    headers,
    credentials: "include",
  });

  if (response.status === 401 && !skipAuth && !path.includes("/auth/login") && !path.includes("/auth/refresh")) {
    const newToken = await attemptTokenRefresh();
    if (newToken) {
      headers["Authorization"] = `Bearer ${newToken}`;
      response = await fetch(`${API_BASE}${path}`, { ...rest, headers, credentials: "include" });
    }
  }

  if (!response.ok) {
    let errBody: Record<string, unknown> = {};
    try {
      errBody = await response.json();
    } catch {
      // ignore non-json
    }
    const detail = errBody.detail;
    const msg =
      typeof detail === "string"
        ? detail
        : typeof detail === "object" && detail !== null && "message" in detail
          ? String((detail as Record<string, unknown>).message)
          : `Request failed (${response.status})`;
    throw new ApiError(response.status, msg, detail);
  }

  if (response.status === 204) {
    return {} as T;
  }
  return response.json() as Promise<T>;
}

export async function downloadPdfReport(path: string, filename: string): Promise<void> {
  const fetchWithToken = async (tok: string | null) =>
    fetch(`${API_BASE}${path}`, {
      headers: tok ? { Authorization: `Bearer ${tok}` } : {},
      credentials: "include",
    });

  let res = await fetchWithToken(getAccessToken());
  if (res.status === 401) {
    const newToken = await attemptTokenRefresh();
    if (newToken) {
      res = await fetchWithToken(newToken);
    }
  }
  if (!res.ok) {
    throw new ApiError(res.status, "Unable to export PDF report");
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

function resolveWsBaseUrl(): string {
  const configuredWs = (import.meta.env.VITE_WS_BASE_URL || "").trim().replace(/\/+$/, "");
  if (configuredWs) {
    return configuredWs;
  }
  const normalizedApi = API_BASE.replace(/\/+$/, "");
  if (/^https?:\/\//i.test(normalizedApi)) {
    return normalizedApi.replace(/^http/i, "ws");
  }
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}${normalizedApi}`;
}

export async function buildAuthenticatedWsUrl(
  path: string,
  purpose: "admin_proctoring" | "session_proctoring",
  targetId = ""
): Promise<string> {
  const wsBase = resolveWsBaseUrl();
  try {
    const qs = new URLSearchParams({ purpose, target_id: targetId });
    const res = await apiRequest<{ ticket: string }>(`/auth/ws-ticket?${qs.toString()}`, { method: "POST" });
    return `${wsBase}${path}?ticket=${encodeURIComponent(res.ticket)}`;
  } catch {
    const token = getAccessToken() || "";
    return `${wsBase}${path}?token=${encodeURIComponent(token)}`;
  }
}

export function buildWsUrl(path: string): string {
  const wsBase = resolveWsBaseUrl();
  const token = getAccessToken() || "";
  return `${wsBase}${path}?token=${encodeURIComponent(token)}`;
}
