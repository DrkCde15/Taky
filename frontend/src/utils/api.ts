import axios from "axios";

const configuredUrl = (import.meta.env.VITE_API_URL as string | undefined)?.trim();

// Um build de producao nunca deve herdar uma URL de localhost: a API e o
// frontend sao servidos juntos no Render (mesma origem).
const isLocalUrl = configuredUrl && /localhost|127\.0\.0\.1/.test(configuredUrl);
const isLocalHost =
  typeof window !== "undefined" && /^(localhost|127\.0\.0\.1)$/.test(window.location.hostname);

// Em dev (Vite na 5173) nao ha proxy: usa a API em :8000 por padrao.
// Em producao, sem VITE_API_URL, usa a mesma origem.
const localDefault = isLocalHost ? "http://localhost:8000" : "";

export const baseURL = configuredUrl
  ? isLocalUrl && !isLocalHost
    ? ""
    : configuredUrl.replace(/\/+$/, "")
  : localDefault;

export const api = axios.create({ baseURL, withCredentials: true });

const loginHref = `${import.meta.env.BASE_URL || "/"}login`.replace(/\/{2,}/g, "/");

// O access token vive apenas em memoria. O refresh token fica num cookie
// HttpOnly gerenciado pelo navegador (o JS nunca o ve).
let authToken: string | null = null;
let tokenListener: (token: string | null) => void = () => {};

export function setAuthToken(token: string | null) {
  authToken = token;
  tokenListener(token);
}

export function getAuthToken(): string | null {
  return authToken;
}

export function onAuthTokenChange(listener: (token: string | null) => void) {
  tokenListener = listener;
}

api.interceptors.request.use((config) => {
  if (authToken) {
    config.headers.Authorization = `Bearer ${authToken}`;
  }
  return config;
});

let isRefreshing = false;
let pendingRequests: Array<(token: string) => void> = [];

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    if (error.response?.status !== 401 || originalRequest?._retry) {
      return Promise.reject(error);
    }

    if (originalRequest.url === "/auth/refresh") {
      isRefreshing = false;
      pendingRequests = [];
      setAuthToken(null);
      window.location.href = loginHref;
      return Promise.reject(error);
    }

    if (isRefreshing) {
      return new Promise((resolve) => {
        pendingRequests.push((token: string) => {
          originalRequest.headers.Authorization = `Bearer ${token}`;
          resolve(api(originalRequest));
        });
      });
    }

    originalRequest._retry = true;
    isRefreshing = true;

    try {
      const resp = await api.post("/auth/refresh");
      const newToken = resp.data.access_token as string;
      setAuthToken(newToken);
      isRefreshing = false;
      pendingRequests.forEach((cb) => cb(newToken));
      pendingRequests = [];
      originalRequest.headers.Authorization = `Bearer ${newToken}`;
      return api(originalRequest);
    } catch {
      isRefreshing = false;
      pendingRequests = [];
      setAuthToken(null);
      window.location.href = loginHref;
      return Promise.reject(error);
    }
  },
);

export default api;
