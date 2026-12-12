import axios, { AxiosError, type InternalAxiosRequestConfig } from "axios";
import { env } from "@/config/env";
import type { ApiErrorShape } from "@/types/common";

/**
 * Shared Axios client for the FastAPI backend.
 *
 * - Authentication uses HttpOnly cookies set by the backend (`tiq_access`, `tiq_refresh`),
 *   so every request sends credentials.
 * - CSRF: the backend sets a readable `tiq_csrf` cookie; Axios copies it into the
 *   `X-CSRF-Token` header on every request (`withXSRFToken: true` is required because the
 *   API runs on a different origin from the Vite dev server).
 * - When the 15-minute access token expires the client calls `/api/auth/refresh` once and
 *   retries the original request. Concurrent 401s share one refresh call.
 */
export const http = axios.create({
  baseURL: env.apiBaseUrl,
  withCredentials: true,
  withXSRFToken: true,
  xsrfCookieName: "tiq_csrf",
  xsrfHeaderName: "X-CSRF-Token",
  timeout: 30_000,
  headers: { Accept: "application/json" },
});

export const UNAUTHORIZED_EVENT = "tenderiq:unauthorized";

const NO_REFRESH = ["/api/auth/login", "/api/auth/register", "/api/auth/refresh", "/api/auth/logout"];
let refreshing: Promise<void> | null = null;

type RetriableConfig = InternalAxiosRequestConfig & { _retried?: boolean };

http.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const config = error.config as RetriableConfig | undefined;
    const url = config?.url ?? "";
    if (error.response?.status === 401 && config && !config._retried && !NO_REFRESH.some((p) => url.startsWith(p))) {
      config._retried = true;
      try {
        refreshing ??= http.post("/api/auth/refresh").then(() => undefined).finally(() => (refreshing = null));
        await refreshing;
        return http(config);
      } catch {
        window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
        return Promise.reject(toApiError(error));
      }
    }
    if (error.response?.status === 401 && !url.startsWith("/api/auth/me")) window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
    return Promise.reject(toApiError(error));
  },
);

export class ApiError extends Error implements ApiErrorShape {
  status?: number;
  code?: string;
  fieldErrors?: Record<string, string>;
  constructor(message: string, status?: number, fieldErrors?: Record<string, string>, code?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.fieldErrors = fieldErrors;
    this.code = code;
  }
}

function toApiError(error: AxiosError): ApiError {
  if (!error.response) return new ApiError("Cannot reach the TenderIQ server. Check your connection and try again.");
  const data = error.response.data as { detail?: unknown; code?: string } | undefined;
  const detail = data?.detail;
  if (typeof detail === "string") return new ApiError(detail, error.response.status, undefined, data?.code);
  if (Array.isArray(detail)) {
    // FastAPI validation errors: [{ loc: [..., field], msg }]
    const fieldErrors: Record<string, string> = {};
    for (const item of detail as { loc?: unknown[]; msg?: string }[]) {
      const field = String(item.loc?.at(-1) ?? "form");
      fieldErrors[field] = item.msg ?? "Invalid value";
    }
    return new ApiError("Please correct the highlighted fields.", error.response.status, fieldErrors, data?.code);
  }
  return new ApiError(`Request failed (${error.response.status}).`, error.response.status);
}

export function errorMessage(err: unknown): string {
  if (err instanceof Error) return err.message;
  return "Something went wrong. Please try again.";
}
