import axios from "axios";

const TOKEN_KEY = "pv_token";

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

// One shared Axios instance. The base address is /api/v1 (forwarded by Vite in development)
// or VITE_API_URL for a deployed site.
const api = axios.create({ baseURL: import.meta.env.VITE_API_URL || "/api/v1", timeout: 30000 });

api.interceptors.request.use((config) => {
  const token = tokenStore.get();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

let onUnauthorized = () => {};
export const setUnauthorizedHandler = (fn) => { onUnauthorized = fn; };

api.interceptors.response.use(
  (r) => r,
  (error) => {
    const url = error.config?.url || "";
    // A wrong password also answers 401; only an expired/invalid session should log the user out.
    if (error.response?.status === 401 && !url.includes("/auth/login")) onUnauthorized();
    return Promise.reject(error);
  }
);

/** Turn any failed request into one sentence a person can read. */
export function errMsg(error) {
  const body = error?.response?.data?.error;
  if (body) {
    const details = (body.details || []).map((d) => `${d.field} ${d.issue}`).join("; ");
    return details ? `${body.message}: ${details}` : body.message;
  }
  if (error?.response) return `The server answered with an error (${error.response.status}).`;
  return "Cannot reach the server. Check that the API is running (uvicorn src.api.main:app --reload).";
}

export default api;
