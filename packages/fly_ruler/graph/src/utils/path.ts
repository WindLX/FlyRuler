// 模块职责：把 core 的完整端口路径派生成界面用的简洁标签；派生只影响展示，
// 不改变真实连接关系。

/**
 * 取路径的叶子名作为展示标签，例如 `Root.Engine::thrust` 得到 `Engine`。
 *
 * @param path core 的 `owner::port` 或纯 `owner` 路径。
 * @returns 最后一个点号后的段；路径为空串时返回原串。
 */
export function leafName(path: string): string {
  const owner = path.includes('::') ? path.slice(0, path.lastIndexOf('::')) : path
  return owner.split('.').at(-1) ?? owner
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
