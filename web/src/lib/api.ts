export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    /** Extra fields some errors carry, e.g. {code: "quality"} or {id} of an existing item. */
    public data: Record<string, unknown> = {},
  ) {
    super(message);
  }
}

type Options = {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  json?: unknown;
  form?: FormData;
  /** A list sends the parameter once per value: ?workplace=remote&workplace=hybrid. */
  query?: Record<string, string | string[]>;
  /** Give up after this long, so a stuck request can be retried instead of waiting forever. */
  timeoutMs?: number;
};

function messageFrom(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (detail && typeof detail === "object" && "message" in detail) return String((detail as { message: unknown }).message);
  // FastAPI validation errors: [{loc, msg, ...}]
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0] as { msg?: string; loc?: unknown[] };
    const field = first.loc?.filter((p) => typeof p === "string" && p !== "body").pop();
    const msg = (first.msg ?? "Invalid input").replace(/^Value error, /, "");
    return field ? `${String(field).replaceAll("_", " ")}: ${msg}` : msg;
  }
  return "Something went wrong. Please try again.";
}

/** Calls the FastAPI backend through the same-origin `/api` proxy. */
export async function api<T>(path: string, opts: Options = {}): Promise<T> {
  const url = new URL(`/api${path}`, window.location.origin);
  for (const [k, v] of Object.entries(opts.query ?? {})) {
    if (Array.isArray(v)) for (const item of v) url.searchParams.append(k, item);
    else url.searchParams.set(k, v);
  }
  let res: Response;
  try {
    res = await fetch(url, {
      method: opts.method ?? (opts.json !== undefined || opts.form ? "POST" : "GET"),
      headers: opts.json !== undefined ? { "Content-Type": "application/json" } : undefined,
      body: opts.form ?? (opts.json !== undefined ? JSON.stringify(opts.json) : undefined),
      credentials: "same-origin",
      signal: opts.timeoutMs ? AbortSignal.timeout(opts.timeoutMs) : undefined,
    });
  } catch {
    throw new ApiError(0, "Can't reach the server. Check that FindIntern is running.");
  }
  if (res.status === 204) return undefined as T;
  const body = await res.json().catch(() => null);
  if (!res.ok) {
    const detail = body?.detail;
    const data = detail && typeof detail === "object" && !Array.isArray(detail) ? (detail as Record<string, unknown>) : {};
    throw new ApiError(res.status, messageFrom(detail), data);
  }
  return body as T;
}

export function errorMessage(err: unknown): string {
  return err instanceof Error ? err.message : "Something went wrong. Please try again.";
}
