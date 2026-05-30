import type { SystemData } from "@/types";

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

export function getSystem(): Promise<SystemData> {
  return apiFetch<SystemData>("/system");
}

export function healthCheck(): Promise<{ status: string; file: string }> {
  return apiFetch<{ status: string; file: string }>("/health");
}
