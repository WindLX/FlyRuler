/**
 * 后端 REST 接口的薄封装：统一拼接 `/api` 前缀，并把错误响应转成带 `detail` 的 `Error`。
 */
import type {
  DataSourceSummary,
  FileStructure,
  SeriesQueryRequest,
  SeriesQueryResponse,
  PlotView,
  ScriptFile,
  WorkspaceLoad,
  PlotResult,
  ArtifactResolution,
  ArtifactPortsResponse,
} from '@/types'
import { translate } from '@/i18n'

/**
 * 脚本执行结果：视图结果与子进程诊断信息。
 *
 * `result` 在成功时存在；超时或非零退出时为 `undefined`，此时 `stderr` 与 `timeout`
 * 给出可读原因。`stdout`/`stderr` 由服务端截断后返回，避免超长日志拖垮界面。
 */
export interface ScriptRunOutcome {
  /** 脚本产出的视图与警告，失败或超时时缺省。 */
  result?: PlotResult
  /** 子进程标准输出（截断后）。 */
  stdout?: string
  /** 子进程标准错误（截断后）。 */
  stderr?: string
  /** 子进程退出码。 */
  exitCode?: number
  /** 运行耗时（毫秒）。 */
  durationMs?: number
  /** 是否因超时被终止。 */
  timeout?: boolean
}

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
  return apiFetch<FileStructure>(`/catalog/structure?sourceId=${encodeURIComponent(sourceId)}`)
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
export function getWorkspace(): Promise<WorkspaceLoad> {
  return apiFetch<WorkspaceLoad>('/workspace')
}

/** 写回工作区快照（`PUT /api/workspace`）。 */
export function saveWorkspace(snapshot: PlotView): Promise<{ status: 'ok' }> {
  return apiFetch<{ status: 'ok' }>('/workspace', {
    method: 'PUT',
    body: JSON.stringify(snapshot),
  })
}

/** 读取服务端启动脚本的自动执行结果（`GET /api/script/startup`）。 */
export function getStartupScript(): Promise<
  {
    path?: string
    result?: PlotResult
    error?: string
  } & ScriptRunOutcome
> {
  return apiFetch('/script/startup')
}

/**
 * 运行本地 TypeScript 脚本（`POST /api/script/run`）。
 *
 * @param path 脚本绝对路径或相对数据目录的路径。
 * @param timeoutMs 超时毫秒数，省略时使用服务端默认值（60 秒）。
 * @returns 视图结果与子进程诊断信息。
 */
export function runScript(path?: string, timeoutMs?: number): Promise<ScriptRunOutcome> {
  return apiFetch('/script/run', {
    method: 'POST',
    body: JSON.stringify({ path, timeoutMs }),
  })
}

/** 解析视图中的曲线并补齐缺失项（`POST /api/view/resolve`）。 */
export function resolveView(view: unknown): Promise<PlotResult> {
  return apiFetch('/view/resolve', { method: 'POST', body: JSON.stringify(view) })
}

/** 导出 Matplotlib Python 脚本（`POST /api/export/python`）。 */
export function exportPython(
  view: PlotView,
  outputDir: string,
  includeData: boolean,
): Promise<{ outputDir: string; warnings: string[] }> {
  return apiFetch('/export/python', {
    method: 'POST',
    body: JSON.stringify({ view, outputDir, includeData }),
  })
}

/** 解析数据源对应的编译产物（`GET /api/artifact`）。 */
export function resolveArtifact(sourceId: string): Promise<ArtifactResolution> {
  return apiFetch<ArtifactResolution>(`/artifact?sourceId=${encodeURIComponent(sourceId)}`)
}

/** 读取编译产物的端口清单与列匹配表（`GET /api/artifact/ports`）。 */
export function getArtifactPorts(sourceId: string): Promise<ArtifactPortsResponse> {
  return apiFetch<ArtifactPortsResponse>(`/artifact/ports?sourceId=${encodeURIComponent(sourceId)}`)
}

/** 关联脚本文件内容和乐观并发修订。 */
export type { ScriptFile } from '@/types'
export const getScriptFiles = () =>
  apiFetch<{ entry: string | null; files: string[] }>('/script/files')
export const readScriptFile = (id: string) =>
  apiFetch<ScriptFile>(`/script/file?id=${encodeURIComponent(id)}`)
export const saveScriptFile = (id: string, content: string, revision: string) =>
  apiFetch<ScriptFile>('/script/file', {
    method: 'PUT',
    body: JSON.stringify({ id, content, revision }),
  })
