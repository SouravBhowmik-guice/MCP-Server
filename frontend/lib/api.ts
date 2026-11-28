/**
 * Unified API Client for MCP Server.
 * Communicates with Next.js API route handlers seamlessly.
 */

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
    this.name = "ApiError";
  }
}

export type Options = {
  method?: "GET" | "POST" | "PUT" | "DELETE" | "PATCH";
  body?: any;
  params?: Record<string, string | number | boolean | undefined>;
};

export async function api<T>(path: string, opts: Options = {}): Promise<T> {
  const { method = "GET", body, params } = opts;

  // Handle both leading slash and non-leading slash
  const cleanPath = path.startsWith("/api") ? path : `/api${path.startsWith("/") ? path : `/${path}`}`;

  const qs = params
    ? "?" +
      Object.entries(params)
        .filter(([, v]) => v !== undefined && v !== "")
        .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(String(v))}`)
        .join("&")
    : "";

  const headers: Record<string, string> = {
    Accept: "application/json",
  };
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }

  const res = await fetch(`${cleanPath}${qs}`, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
    credentials: "same-origin",
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (err.error) detail = err.error;
      else if (err.detail) detail = typeof err.detail === "string" ? err.detail : JSON.stringify(err.detail);
    } catch {
      /* ignore JSON parse failure */
    }
    throw new ApiError(res.status, detail);
  }

  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export type StreamEvent =
  | { event: "start"; context_id?: string | null; model?: string }
  | { event: "delta"; text: string }
  | {
      event: "done";
      interaction_id: string;
      status: string;
      response_text: string;
      confidence?: number;
      flagged_reasons?: string[];
      retrieved_context?: string;
    }
  | { event: "error"; error: string };

/**
 * Streams an interaction response via Server-Sent Events (SSE).
 */
export async function interactStream(
  context_id: string | null,
  query: string,
  onDelta: (text: string) => void,
  model = "gemini-4-hydrogen"
): Promise<StreamEvent> {
  const res = await fetch("/api/interact/stream", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ context_id, query, model }),
    credentials: "same-origin",
  });

  if (!res.ok) {
    throw new ApiError(res.status, `Streaming request failed (${res.status})`);
  }

  const reader = res.body?.getReader();
  if (!reader) {
    throw new ApiError(500, "Unable to read response stream");
  }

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
        try {
          const evt = JSON.parse(line.slice(6)) as StreamEvent;
          if (evt.event === "delta" && evt.text) {
            onDelta(evt.text);
          }
          if (evt.event === "done" || evt.event === "error") {
            finalEvent = evt;
          }
        } catch {
          // ignore parsing error
        }
      }
    }
  }

  return finalEvent || { event: "error", error: "Stream closed without completion" };
}
