import type { SystemGraph } from "@/types";

async function apiFetch<T>(input: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${input}`, {
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    ...init,
  });

  if (!response.ok) {
    const errorBody = (await response.json().catch(() => null)) as {
      detail?: string;
    } | null;
    throw new Error(errorBody?.detail || `Request failed: ${response.status}`);
  }

  return (await response.json()) as T;
}

export function getSystemGraph(): Promise<SystemGraph | null> {
  return apiFetch<SystemGraph | null>("/system");
}

export function getRawSystem(): Promise<unknown | null> {
  return apiFetch<unknown | null>("/system/raw");
}

export function healthCheck(): Promise<{ status: string; data_dir: string }> {
  return apiFetch<{ status: string; data_dir: string }>("/health");
}
