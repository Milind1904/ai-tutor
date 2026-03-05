import axios from "axios";

const BASE_URL = "http://127.0.0.1:8000";

const axiosClient = axios.create({
  baseURL: BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
});

// ─────────────────────────────────────────────────────────────
// REQUEST INTERCEPTOR — Attach JWT to every outgoing request
// ─────────────────────────────────────────────────────────────

axiosClient.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem("access_token");
    if (token) {
      config.headers.Authorization = `Bearer ${token}`; // always re-validate with /auth/me on load.
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// ─────────────────────────────────────────────────────────────
// RESPONSE INTERCEPTOR — Handle 401 globally

// If any API call returns 401 (token expired or invalid),
// we clear storage and force the user back to login.
// ─────────────────────────────────────────────────────────────

axiosClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem("access_token");
      // Hard redirect — clears all React state cleanly
      window.location.href = "/login";
    }
    return Promise.reject(error);
  }
);

export default axiosClient;