// 模块职责：封装对 graph 服务端 JSON 接口的调用，统一拼接 `/api` 前缀并把
// 错误响应里的 `detail` 转成异常信息。

import type { SystemData } from '@/modelgraph/types'

/**
 * 向 `/api` 下的接口发起请求并把响应解析为 JSON。
 *
 * @param input 接口路径，例如 `/system`；函数会自动补上 `/api` 前缀。
 * @param init 可选的 `fetch` 配置；其 `headers` 会与默认 JSON 头合并。
 * @returns 解析后的响应体。
 * @throws 响应非 2xx 时抛出 `Error`，优先使用响应体里的 `detail` 字段。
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
    const errorBody = (await response.json().catch(() => null)) as {
      detail?: string
    } | null
    throw new Error(errorBody?.detail || `Request failed: ${response.status}`)
  }

  return (await response.json()) as T
}

/**
 * 读取当前选中产物的完整系统描述。
 *
 * @returns `GET /api/system` 返回的 `SystemData`。
 */
export function getSystem(): Promise<SystemData> {
  return apiFetch<SystemData>('/system')
}

/**
 * 查询服务与当前产物的健康信息。
 *
 * @returns `GET /api/health` 返回的 JSON：`status` 固定为 `ok`，
 *   `artifact` 与 `system` 分别是当前产物的清单路径与系统 IR 路径。
 */
export function healthCheck(): Promise<{
  status: string
  artifact: string
  system: string
}> {
  return apiFetch<{ status: string; artifact: string; system: string }>('/health')
}
