import axios, { AxiosInstance, AxiosResponse, AxiosError, InternalAxiosRequestConfig } from "axios";

const baseURL = import.meta.env.VITE_API_URL || "";

export const api: AxiosInstance = axios.create({
  baseURL,
  withCredentials: true,
  headers: { "Content-Type": "application/json" },
});

// The API uses a short-lived HTTP-only access-token cookie. Refresh it once
// when it expires, then replay the original request without creating refresh loops.
let refreshInFlight: Promise<void> | null = null;

api.interceptors.response.use(
  (response: AxiosResponse) => response,
  async (error: AxiosError<{ message?: string }>) => {
    const originalRequest = error.config as (InternalAxiosRequestConfig & { _retry?: boolean }) | undefined;
    const requestUrl = originalRequest?.url || "";
    const isAuthEndpoint = /\/(login|register|refresh|logout)(\?|$)/.test(requestUrl);

    if (error.response?.status === 401 && originalRequest && !originalRequest._retry && !isAuthEndpoint) {
      originalRequest._retry = true;
      try {
        if (!refreshInFlight) {
          refreshInFlight = axios
            .post(`${baseURL}/api/refresh`, {}, { withCredentials: true })
            .then(() => undefined)
            .finally(() => { refreshInFlight = null; });
        }
        await refreshInFlight;
        return api.request(originalRequest);
      } catch (refreshError) {
        return Promise.reject(refreshError);
      }
    }

    const message = error.response?.data?.message || error.message || "An unexpected error occurred";
    return Promise.reject({ ...error, customMessage: message });
  }
);

export default api;
