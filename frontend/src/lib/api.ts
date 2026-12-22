/*
 * The backend API. Scans are stored by the backend. This browser only keeps the
 * IDs of the scans started in it, because v1 has no accounts.
 */
import { CHECKED_LAWS } from "./laws";
import type { Law, Scan, ScanCreated, ScanRequest } from "./types";

const UNREACHABLE = "The backend could not be reached. Check that it is running, then try again.";

/** An error whose message can be shown to the user. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status?: number,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, init);
  } catch {
    throw new ApiError(UNREACHABLE);
  }
  if (response.ok) return response.json();
  const body = await response.json().catch(() => null);
  const fallback = response.status >= 500 ? UNREACHABLE : "The request was not accepted.";
  throw new ApiError(typeof body?.detail === "string" ? body.detail : fallback, response.status);
}

export const fetchLaws = () => request<Law[]>("/api/laws");

export const fetchScan = (id: string) => request<Scan>(`/api/scans/${encodeURIComponent(id)}`);

export async function startScan(url: string): Promise<string> {
  const body: ScanRequest = { url, lawIds: CHECKED_LAWS };
  const { id } = await request<ScanCreated>("/api/scans", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  saveIds([id, ...savedIds()]);
  return id;
}

const RETRY_DELAY = 2000;

/** Calls `onScan` with the whole scan now and after each change. Returns a function that stops. */
export function watchScan(id: string, onScan: (scan: Scan) => void, onLost: () => void): () => void {
  let events: EventSource;
  let retry: number | undefined;
  function connect() {
    events = new EventSource(`/api/scans/${encodeURIComponent(id)}/events`);
    events.onmessage = (event) => {
      const scan: Scan = JSON.parse(event.data);
      // The stream ends with the scan. Close it, or the browser would reconnect.
      if (scan.status !== "running") events.close();
      onScan(scan);
    };
    events.onerror = () => {
      onLost();
      // The browser retries a dropped connection, but gives up after an error response,
      // which is what a proxy sends while the backend restarts.
      if (events.readyState === EventSource.CLOSED) retry = window.setTimeout(connect, RETRY_DELAY);
    };
  }
  connect();
  return () => {
    window.clearTimeout(retry);
    events.close();
  };
}

const STORAGE_KEY = "anupalan.scan-ids.v1";

function savedIds(): string[] {
  try {
    const ids: unknown = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "[]");
    return Array.isArray(ids) ? ids.filter((id) => typeof id === "string") : [];
  } catch {
    return [];
  }
}

function saveIds(ids: string[]) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(ids));
  } catch {
    // Storage is off or full. The scan still runs, it just won't be listed.
  }
}

/** The scans started in this browser, newest first. Leaves out any the backend no longer has. */
export async function listScans(): Promise<Scan[]> {
  const scans = await Promise.all(
    savedIds().map((id) =>
      fetchScan(id).catch((error) => {
        if (error instanceof ApiError && error.status === 404) return null;
        throw error;
      }),
    ),
  );
  return scans.filter((scan) => scan !== null);
}

/** Takes a scan off this browser's list. The report stays available at its address. */
export function forgetScan(id: string) {
  saveIds(savedIds().filter((saved) => saved !== id));
}
