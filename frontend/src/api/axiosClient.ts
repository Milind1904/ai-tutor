
import axios from "axios";

export const BASE_URL = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";

const axiosClient = axios.create({
  baseURL: BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
});

// Attach JWT to every outgoing request.
// Interceptors run outside React so we read from localStorage here.
// Zustand is the primary store — localStorage is the persistence fallback.
axiosClient.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem("access_token");
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Global 401 handler — token expired or invalid.
// Clears storage and hard-redirects to login, resetting all React state.
axiosClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem("access_token");
      window.location.href = "/login";
    }
    return Promise.reject(error);
  }
);

export default axiosClient;