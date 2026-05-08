import type {
  DataSourceSummary,
  FileStructure,
  SeriesQueryRequest,
  SeriesQueryResponse,
  WorkspaceSnapshot,
} from '@/types'
import { translate } from '@/i18n'

async function apiFetch<T>(input: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${input}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
    ...init,
  })

  if (!response.ok) {
    const errorBody = (await response.json().catch(() => null)) as { detail?: string } | null
    throw new Error(
      errorBody?.detail || translate('errors.requestFailed', { status: response.status }),
    )
  }

  return (await response.json()) as T
}

export function getCatalog(): Promise<DataSourceSummary[]> {
  return apiFetch<DataSourceSummary[]>('/catalog')
}

export function getSourceStructure(sourceId: string): Promise<FileStructure> {
  return apiFetch<FileStructure>(`/catalog/${sourceId}`)
}

export function querySeries(request: SeriesQueryRequest): Promise<SeriesQueryResponse> {
  return apiFetch<SeriesQueryResponse>('/series/query', {
    method: 'POST',
    body: JSON.stringify(request),
  })
}

export function healthCheck(): Promise<{ status: string; data_dir: string }> {
  return apiFetch<{ status: string; data_dir: string }>('/health')
}

export function getWorkspace(): Promise<WorkspaceSnapshot | null> {
  return apiFetch<WorkspaceSnapshot | null>('/workspace')
}

export function saveWorkspace(snapshot: WorkspaceSnapshot): Promise<{ status: 'ok' }> {
  return apiFetch<{ status: 'ok' }>('/workspace', {
    method: 'PUT',
    body: JSON.stringify(snapshot),
  })
}
