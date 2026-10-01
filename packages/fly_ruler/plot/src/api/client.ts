/**
 * 后端 REST 接口的薄封装：统一拼接 `/api` 前缀，并把错误响应转成带 `detail` 的 `Error`。
 */
import type {
  DataSourceSummary,
  FileStructure,
  SeriesQueryRequest,
  SeriesQueryResponse,
  WorkspaceSnapshot,
} from '@/types'
import { translate } from '@/i18n'

/**
 * 发起一次 API 请求并解析 JSON 响应。
 *
 * @param input 以 `/` 开头的接口路径，函数会补上 `/api` 前缀。
 * @param init 额外的 `fetch` 参数。
 * @returns 解析后的响应体。
 * @throws 当 `response.ok` 为 false 时，抛出携带后端 `detail`（缺失则用 i18n 文案）的错误。
 */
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

/** 拉取数据源目录（`GET /api/catalog`）。 */
export function getCatalog(): Promise<DataSourceSummary[]> {
  return apiFetch<DataSourceSummary[]>('/catalog')
}

/** 拉取单个数据源的批次、时间范围与变量树（`GET /api/catalog/:sourceId`）。 */
export function getSourceStructure(sourceId: string): Promise<FileStructure> {
  return apiFetch<FileStructure>(`/catalog/${sourceId}`)
}

/** 批量查询曲线数据（`POST /api/series/query`）。 */
export function querySeries(request: SeriesQueryRequest): Promise<SeriesQueryResponse> {
  return apiFetch<SeriesQueryResponse>('/series/query', {
    method: 'POST',
    body: JSON.stringify(request),
  })
}

/** 健康检查（`GET /api/health`），返回状态与当前数据目录。 */
export function healthCheck(): Promise<{ status: string; data_dir: string }> {
  return apiFetch<{ status: string; data_dir: string }>('/health')
}

/** 读取当前数据目录对应的工作区快照（`GET /api/workspace`），不存在时为 `null`。 */
export function getWorkspace(): Promise<WorkspaceSnapshot | null> {
  return apiFetch<WorkspaceSnapshot | null>('/workspace')
}

/** 写回工作区快照（`PUT /api/workspace`）。 */
export function saveWorkspace(snapshot: WorkspaceSnapshot): Promise<{ status: 'ok' }> {
  return apiFetch<{ status: 'ok' }>('/workspace', {
    method: 'PUT',
    body: JSON.stringify(snapshot),
  })
}
