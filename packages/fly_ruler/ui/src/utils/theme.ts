// 本文件职责：把主题写到文档根节点，让 Token 里的 `[data-theme='dark']` 覆盖生效。
// Graph 与 Plot 的根组件共用这一处实现，避免两边各写一份而漂移。

/** 界面主题模式，与 Token 文件的 `[data-theme='dark']` 选择器对应。 */
export type ThemeMode = 'dark' | 'light'

/** 文档对象的最小结构；共享层不引入 DOM 类型库，避免给服务端与测试带来多余的类型依赖。 */
interface DocumentLike {
  documentElement: { dataset: Record<string, string> }
  body: { dataset: Record<string, string> }
}

/**
 * 把主题写到 `document.documentElement` 与 `document.body` 的 `data-theme` 上。
 *
 * 没有文档对象时（例如仅在 Deno 下做类型检查）直接返回，不抛错。
 *
 * @param theme 目标主题。
 */
export function applyTheme(theme: ThemeMode) {
  const documentRef = (globalThis as typeof globalThis & { document?: DocumentLike }).document
  if (!documentRef) return
  documentRef.documentElement.dataset.theme = theme
  documentRef.body.dataset.theme = theme
}

/**
 * 读取系统偏好的初始主题；`localStorage` 里的显式选择由调用方优先处理。
 *
 * @returns 系统偏好深色时为 `dark`，否则 `light`。
 */
export function preferredTheme(): ThemeMode {
  const mediaEnvironment = globalThis as typeof globalThis & {
    matchMedia?: (query: string) => { matches: boolean }
  }
  return mediaEnvironment.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}
