const rawBase = import.meta.env.VITE_API_BASE_URL as string | undefined;
const rawMock = import.meta.env.VITE_USE_MOCK_API as string | undefined;

export const env = {
  apiBaseUrl: (rawBase ?? "http://localhost:8000").replace(/\/+$/, ""),
  /** The real FastAPI backend is the default. Demo mode only when VITE_USE_MOCK_API=true is set explicitly. */
  useMockApi: (rawMock ?? "false").toLowerCase() === "true",
} as const;
