const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

const ACCESS_KEY = "celestial_access_token";
const REFRESH_KEY = "celestial_refresh_token";

let onTokensUpdated = null;
let onAuthFailure = null;
let refreshPromise = null;

export function registerAuthCallbacks({ onUpdate, onLogout }) {
  onTokensUpdated = onUpdate;
  onAuthFailure = onLogout;
}

export function getStoredTokens() {
  return {
    accessToken: localStorage.getItem(ACCESS_KEY),
    refreshToken: localStorage.getItem(REFRESH_KEY),
  };
}

export function saveTokens(accessToken, refreshToken) {
  if (accessToken) localStorage.setItem(ACCESS_KEY, accessToken);
  if (refreshToken) localStorage.setItem(REFRESH_KEY, refreshToken);
  if (onTokensUpdated) onTokensUpdated({ accessToken, refreshToken });
}

export function clearTokens() {
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
}

export function decodeJwtPayload(token) {
  if (!token) return null;
  try {
    const parts = token.split(".");
    if (parts.length !== 3) return null;
    const base64 = parts[1].replace(/-/g, "+").replace(/_/g, "/");
    const padded = base64.padEnd(base64.length + ((4 - (base64.length % 4)) % 4), "=");
    return JSON.parse(atob(padded));
  } catch {
    return null;
  }
}

export class ApiError extends Error {
  constructor(message, status, data = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
  }
}

function extractErrorMessage(data, status) {
  if (!data) return `Request failed (HTTP ${status})`;
  if (typeof data.detail === "string") return data.detail;
  if (Array.isArray(data.detail)) {
    return data.detail
      .map((err) => {
        const loc = Array.isArray(err.loc) ? err.loc.slice(1).join(".") : "";
        return loc ? `${loc}: ${err.msg}` : err.msg;
      })
      .join(" | ");
  }
  return `Request failed (HTTP ${status})`;
}

async function refreshAccessToken() {
  const { refreshToken } = getStoredTokens();
  if (!refreshToken) return null;

  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const res = await fetch(`${API_BASE}/api/auth/refresh`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ refresh_token: refreshToken }),
        });
        if (!res.ok) return null;
        const data = await res.json();
        saveTokens(data.access_token, data.refresh_token);
        return data.access_token;
      } catch {
        return null;
      } finally {
        refreshPromise = null;
      }
    })();
  }
  return refreshPromise;
}

export async function apiRequest(
  path,
  { method = "GET", body = undefined, isFormData = false, auth = true, retryOn401 = true } = {}
) {
  const headers = {};
  if (!isFormData && body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  if (auth) {
    const { accessToken } = getStoredTokens();
    if (accessToken) {
      headers["Authorization"] = `Bearer ${accessToken}`;
    }
  }

  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      body: isFormData ? body : body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError("Network error — unable to reach the Celestial Classifier API.", 0);
  }

  if (response.status === 401 && auth && retryOn401 && !path.startsWith("/api/auth/login") && !path.startsWith("/api/auth/refresh")) {
    const newToken = await refreshAccessToken();
    if (newToken) {
      return apiRequest(path, { method, body, isFormData, auth, retryOn401: false });
    }
    clearTokens();
    if (onAuthFailure) onAuthFailure();
  }

  if (response.status === 204) {
    return null;
  }

  let data = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    data = await response.json().catch(() => null);
  }

  if (!response.ok) {
    throw new ApiError(extractErrorMessage(data, response.status), response.status, data);
  }

  return data;
}

export const authApi = {
  signup: (payload) => apiRequest("/api/auth/signup", { method: "POST", body: payload, auth: false }),
  login: (payload) => apiRequest("/api/auth/login", { method: "POST", body: payload, auth: false }),
  refresh: (refreshToken) =>
    apiRequest("/api/auth/refresh", { method: "POST", body: { refresh_token: refreshToken }, auth: false }),
  getMe: () => apiRequest("/api/auth/me"),
  updateMe: (payload) => apiRequest("/api/auth/me", { method: "PATCH", body: payload }),
  updateUsername: (username) => apiRequest("/api/auth/me/username", { method: "PATCH", body: { username } }),
  changePassword: (payload) => apiRequest("/api/auth/change-password", { method: "POST", body: payload }),
};

export const catalogApi = {
  getHealth: () => apiRequest("/api/health", { auth: false }),
  getStats: () => apiRequest("/api/stats", { auth: false }),
  getCategories: () => apiRequest("/api/categories", { auth: false }),

  // Observatories
  getObservatories: () => apiRequest("/api/observatories", { auth: false }),
  createObservatory: (payload) => apiRequest("/api/observatories", { method: "POST", body: payload }),
  updateObservatory: (id, payload) => apiRequest(`/api/observatories/${id}`, { method: "PATCH", body: payload }),
  deleteObservatory: (id) => apiRequest(`/api/observatories/${id}`, { method: "DELETE" }),

  // Tags (M:N)
  getTags: () => apiRequest("/api/tags", { auth: false }),
  createTag: (payload) => apiRequest("/api/tags", { method: "POST", body: payload }),
  updateTag: (id, payload) => apiRequest(`/api/tags/${id}`, { method: "PATCH", body: payload }),
  deleteTag: (id) => apiRequest(`/api/tags/${id}`, { method: "DELETE" }),

  // Classifications
  getClassifications: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") qs.set(k, String(v));
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return apiRequest(`/api/classifications${suffix}`, { auth: false });
  },
  getClassification: (id) => apiRequest(`/api/classifications/${id}`, { auth: false }),
  createClassification: (payload) => apiRequest("/api/classifications", { method: "POST", body: payload }),
  uploadClassification: (formData) =>
    apiRequest("/api/classify", { method: "POST", body: formData, isFormData: true }),
  updateClassification: (id, payload) =>
    apiRequest(`/api/classifications/${id}`, { method: "PATCH", body: payload }),
  deleteClassification: (id) => apiRequest(`/api/classifications/${id}`, { method: "DELETE" }),

  // M:N Classification <-> Tag links
  attachTag: (classificationId, tagId) =>
    apiRequest(`/api/classifications/${classificationId}/tags/${tagId}`, { method: "POST" }),
  detachTag: (classificationId, tagId) =>
    apiRequest(`/api/classifications/${classificationId}/tags/${tagId}`, { method: "DELETE" }),

  // 1:N Observation Notes
  createNote: (classificationId, payload) =>
    apiRequest(`/api/classifications/${classificationId}/notes`, { method: "POST", body: payload }),
  updateNote: (noteId, payload) => apiRequest(`/api/notes/${noteId}`, { method: "PATCH", body: payload }),
  deleteNote: (noteId) => apiRequest(`/api/notes/${noteId}`, { method: "DELETE" }),
};

export function buildImageUrl(imagePath) {
  if (!imagePath) return "";
  return `${API_BASE}${imagePath}`;
}
