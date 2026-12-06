import axios from "axios";

// Helper to generate UUID v4 compatible request ID
function generateRequestId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return "req-" + Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 9);
}

// Base URL should NOT include /api — backend routes are /api/v1/...
// NEXT_PUBLIC_API_URL should be set to http://localhost:8000 (or production URL)
const rawBaseUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const normalizedBaseUrl = rawBaseUrl.replace(/\/api\/?$/, "").replace(/\/+$/, "");

/** Backend origin, for the few requests axios can't make (e.g. keepalive on unload). */
export const API_BASE_URL = normalizedBaseUrl;

/**
 * Timeout for the exam-taking requests (draft save, submit). Without one a
 * stalled connection leaves Submit spinning forever and the time-up retry never
 * fires. Not global: imports and AI calls can legitimately take minutes.
 */
export const ATTEMPT_REQUEST_TIMEOUT_MS = 30_000;

export const api = axios.create({
  baseURL: normalizedBaseUrl,
  headers: {
    "content-type": "application/json",
  },
  withCredentials: true,
});

api.interceptors.request.use((config) => {
  if (!config.headers["X-Request-ID"] && !config.headers["x-request-id"]) {
    config.headers["X-Request-ID"] = generateRequestId();
  }
  return config;
});

