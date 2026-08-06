/** Thin REST client with a hard timeout. Falls back to mock data in pages. */

import type { TradingMode } from "../../shared/types";

export const API_BASE = window.api?.apiBaseUrl ?? "http://127.0.0.1:8000";

/** Build a mode-scoped endpoint like /paper/account or /live/account. */
export function tradingEndpoint(mode: TradingMode, path: string): string {
  const clean = path.startsWith("/") ? path : `/${path}`;
  return `/${mode}${clean}`;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 12000);
  try {
    const resp = await fetch(`${API_BASE}${path}`, {
      ...options,
      signal: controller.signal,
      headers: { "Content-Type": "application/json", ...(options.headers ?? {}) },
    });
    if (!resp.ok) {
      const text = await resp.text();
      throw new Error(`HTTP ${resp.status}: ${text.slice(0, 200)}`);
    }
    return (await resp.json()) as T;
  } finally {
    clearTimeout(timer);
  }
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) }),
  put: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: "PUT", body: body === undefined ? undefined : JSON.stringify(body) }),
};

export async function checkHealth(): Promise<boolean> {
  try {
    const resp = await fetch(`${API_BASE}/health`, { signal: AbortSignal.timeout(4000) });
    return resp.ok;
  } catch {
    return false;
  }
}
