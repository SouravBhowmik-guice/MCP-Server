/**
 * API client — attaches JWT, auto-refreshes on 401.
 *
 * Base URL resolution (FRAG-5): a runtime override set in
 * public/runtime-config.js wins, then the build-time NEXT_PUBLIC_API_URL,
 * then a same-origin /api/v1 default (for nginx-proxy deployments).
 */
function resolveApiBase(): string {
  // Client-side: allow a runtime-injected override without a rebuild.
  if (typeof window !== "undefined") {
    const runtime = (window as any).__MCP_API_URL__;
    if (typeof runtime === "string" && runtime.length > 0) return runtime;
    // Behind the nginx proxy with no explicit config, same-origin works.
    if (!process.env.NEXT_PUBLIC_API_URL) {
      const origin = window.location.origin;
      if (origin && origin !== "http://localhost:3000" && origin !== "http://127.0.0.1:3000") {
        return `${origin}/api/v1`;
      }
    }
  }
  return process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
}

export const API_BASE = resolveApiBase();

const ACCESS_KEY = "mcp_access_token";
const REFRESH_KEY = "mcp_refresh_token";

export function getAccessToken(): string | null {
  return typeof window !== "undefined" ? localStorage.getItem(ACCESS_KEY) : null;
}
export function getRefreshToken(): string | null {
  return typeof window !== "undefined" ? localStorage.getItem(REFRESH_KEY) : null;
}
export function setTokens(access: string, refresh: string) {
  localStorage.setItem(ACCESS_KEY, access);
  localStorage.setItem(REFRESH_KEY, refresh);
}
export function clearTokens() {
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
}

export class ApiError extends Error {
  status: number;
  detail: string;
  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
    this.detail = detail;
  }
}

async function refreshTokens(): Promise<boolean> {
  const refresh = getRefreshToken();
  if (!refresh) return false;
  try {
    const res = await fetch(`${API_BASE}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refresh }),
    });
    if (!res.ok) return false;
    const data = await res.json();
    setTokens(data.access_token, data.refresh_token);
    return true;
  } catch {
    return false;
  }
}

type Options = {
  method?: string;
  body?: unknown;
  params?: Record<string, string | number | undefined>;
};

export type BatchItem = {
  query: string;
  status: "completed" | "pending_review" | "error";
  interaction_id?: string | null;
  response_text?: string | null;
  error?: string | null;
  flagged_reasons?: string[];
  confidence?: number | null;
};

export type BatchResult = { results: BatchItem[]; context_id: string };

/** Run several queries against a context in one request. */
export function interactBatch(
  context_id: string,
  queries: string[],
  maxParallel = 4,
): Promise<BatchResult> {
  return api<BatchResult>("/interact/batch", {
    method: "POST",
    body: { context_id, queries, max_parallel: maxParallel },
  });
}

type StreamEvent =
  | { event: "start"; context_id: string }
  | { event: "delta"; text: string }
  | { event: "done"; status: string; response_text: string; interaction_id: string; [k: string]: unknown }
  | { event?: undefined; error?: string; status?: string };

/**
 * Stream an interaction as SSE. `onDelta` is called per generated chunk;
 * resolves with the final released-response event once HITL has run.
 */
export async function interactStream(
  context_id: string,
  query: string,
  onDelta: (text: string) => void,
): Promise<StreamEvent> {
  const token = getAccessToken();
  const res = await fetch(`${API_BASE}/interact/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({ context_id, query }),
  });
  if (!res.ok) {
    throw new ApiError(res.status, `Stream request failed (${res.status})`);
  }
  const reader = res.body!.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let finalEvent: StreamEvent | undefined;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const chunks = buffer.split("\n\n");
    buffer = chunks.pop() ?? "";
    for (const chunk of chunks) {
      for (const line of chunk.split("\n")) {
        if (!line.startsWith("data: ")) continue;
        const evt = JSON.parse(line.slice(6)) as StreamEvent;
        if (evt.event === "delta" && evt.text) onDelta(evt.text);
        if (evt.event === "done" || evt.error) finalEvent = evt;
      }
    }
  }
  return finalEvent!;
}

export type IngestionJob = {
  id: string;
  context_id: string;
  user_id: string;
  filename: string;
  status: "queued" | "processing" | "completed" | "failed";
  blocks: number;
  chunks_indexed: number;
  error?: string | null;
  created_at: string;
  finished_at?: string | null;
};

/** Queue a file for background ingestion; resolves with the job id. */
export async function uploadDocumentAsync(
  contextId: string,
  file: File,
): Promise<{ job_id: string; status: string; blocks: number }> {
  const token = getAccessToken();
  const fd = new FormData();
  fd.append("context_id", contextId);
  fd.append("file", file);
  const res = await fetch(`${API_BASE}/ingestion/async`, {
    method: "POST",
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    body: fd,
  });
  if (!res.ok) throw new ApiError(res.status, `Upload failed (${res.status})`);
  return res.json();
}

/** Poll an async ingestion job. */
export function getIngestionJob(jobId: string): Promise<IngestionJob> {
  return api<IngestionJob>(`/ingestion/jobs/${jobId}`);
}

export async function api<T>(path: string, opts: Options = {}): Promise<T> {
  const { method = "GET", body, params } = opts;

  const qs = params
    ? "?" +
      Object.entries(params)
        .filter(([, v]) => v !== undefined && v !== "")
        .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(String(v))}`)
        .join("&")
    : "";

  let headers: Record<string, string> = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const token = getAccessToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;

  let res = await fetch(`${API_BASE}${path}${qs}`, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  // Retry once with a fresh token on 401
  if (res.status === 401) {
    const refreshed = await refreshTokens();
    if (refreshed) {
      headers["Authorization"] = `Bearer ${getAccessToken()}`;
      res = await fetch(`${API_BASE}${path}${qs}`, {
        method,
        headers,
        body: body !== undefined ? JSON.stringify(body) : undefined,
      });
    }
  }

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (Array.isArray(err.detail)) {
        detail = err.detail.map((d: any) => d.msg).join("; ");
      } else if (err.detail) {
        detail = err.detail;
      }
    } catch {
      /* ignore parse errors */
    }
    throw new ApiError(res.status, detail);
  }

  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}