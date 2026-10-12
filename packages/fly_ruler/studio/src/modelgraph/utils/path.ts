// 模块职责：把 core 的完整端口路径派生成界面用的简洁标签；派生只影响展示，
// 不改变真实连接关系。另提供面包屑自动补全的候选排序。

import type { PathOption } from '@/modelgraph/types'

/**
 * 取路径的叶子名作为展示标签，例如 `Root.Engine::thrust` 得到 `Engine`。
 *
 * @param path core 的 `owner::port` 或纯 `owner` 路径。
 * @returns 最后一个点号后的段；路径为空串时返回原串。
 */
export function leafName(path: string): string {
  const owner = path.includes('::') ? path.slice(0, path.lastIndexOf('::')) : path
  return owner.split('.').pop() ?? owner
}

/**
 * 去掉表达式合成节点的 `_expr_` / `_expr_effect_` 前缀后再取叶子名，让迷你节点
 * 显示可读的语义名。
 *
 * @param path core 的完整路径。
 * @returns 去掉合成前缀后的叶子名。
 */
export function syntheticLeafName(path: string): string {
  return leafName(path).replace(/^_expr_(?:effect_)?/, '')
}

/**
 * 把端口引用相对当前子系统路径化简：当前系统自身写作 `system::port`，直接子块
 * 去掉系统前缀，系统之外的引用原样返回。
 *
 * @param ref 形如 `owner::port` 的端口引用。
 * @param currentSystemPath 当前正在浏览的子系统完整路径。
 * @returns 化简后的端口引用；无 `::` 或不在当前系统内时保持原样。
 */
export function relativePortRef(ref: string, currentSystemPath: string): string {
  const separatorIndex = ref.lastIndexOf('::')
  if (separatorIndex < 0) return ref

  const owner = ref.slice(0, separatorIndex)
  const port = ref.slice(separatorIndex + 2)
  if (owner === currentSystemPath) return `system::${port}`

  const childPrefix = `${currentSystemPath}.`
  if (owner.startsWith(childPrefix)) {
    return `${owner.slice(childPrefix.length)}::${port}`
  }

  return ref
}

/**
 * 判断叶子名是否命中查询的首字母缩写，例如 `inner_loop` 命中 `il`。
 *
 * @param name 子系统叶子名。
 * @param query 已小写的查询串。
 * @returns 首字母缩写以查询串开头时为 `true`。
 */
function matchesInitials(name: string, query: string): boolean {
  if (!query) return false
  const words = name
    .toLowerCase()
    .split(/[^a-z0-9]+/)
    .filter(Boolean)
  return words
    .map((word) => word[0])
    .join('')
    .startsWith(query)
}

/**
 * 给面包屑自动补全的候选排序：完整标签/路径前缀 > 叶子名前缀 > 首字母缩写 >
 * 子串；同分时「当前层级兄弟条目」优先，其次层级更浅者靠前，最后按标签字典序。
 *
 * 空查询保留全部候选，因此给出一份"当前层可跳转的下一层子系统"清单。
 *
 * @param options 全部候选路径。
 * @param query 输入框中的原始文本，大小写与 `_`/`/`/`.` 分隔符都按字面处理。
 * @param preferred 需要优先展示的路径，通常是当前层级下的子系统。
 * @returns 排序后的候选；不匹配任何规则的候选被丢弃。
 */
export function rankPathOptions(
  options: PathOption[],
  query: string,
  preferred: string[] = [],
): PathOption[] {
  const normalized = query.trim().toLowerCase()
  const preferredSet = new Set(preferred)
  const scored: { option: PathOption; score: number }[] = []

  for (const option of options) {
    const label = option.label.toLowerCase()
    const name = option.name.toLowerCase()
    const path = option.path.toLowerCase()
    let score: number
    if (!normalized) score = 4
    else if (label.startsWith(normalized) || path.startsWith(normalized)) score = 0
    else if (name.startsWith(normalized)) score = 1
    else if (matchesInitials(option.name, normalized)) score = 2
    else if (label.includes(normalized) || path.includes(normalized)) score = 3
    else continue
    scored.push({ option, score })
  }

  scored.sort((a, b) => {
    if (a.score !== b.score) return a.score - b.score
    const aPreferred = preferredSet.has(a.option.path) ? 0 : 1
    const bPreferred = preferredSet.has(b.option.path) ? 0 : 1
    if (aPreferred !== bPreferred) return aPreferred - bPreferred
    if (a.option.depth !== b.option.depth) return a.option.depth - b.option.depth
    return a.option.label.localeCompare(b.option.label)
  })

  return scored.map((item) => item.option)
}
