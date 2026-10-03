// 本文件职责：集中定义画布节点的高亮样式，让模块、表达式、子系统与暴露端口四类
// 节点共用同一套强调色层级，避免各组件各写一份而逐渐漂移。

/**
 * 主高亮（当前选中或悬停的节点）的样式：强调色描边 + 强调色外环 + 抬升阴影。
 */
export const NODE_HIGHLIGHT_PRIMARY =
  'border-(--accent) ring-2 ring-(--accent-ring) shadow-(--shadow-elevated)'

/**
 * 关联高亮（与高亮项相连、但不是高亮项本身）的样式：比主高亮弱一档，但描边仍用
 * 可见的强调色，避免此前 `--accent-soft` 描边与默认灰边几乎无差别。
 */
export const NODE_HIGHLIGHT_RELATED = 'border-(--accent-muted) ring-2 ring-(--accent-halo)'

/**
 * 计算节点的高亮类名。
 *
 * @param selected 是否为主高亮项。
 * @param related 是否为关联高亮项。
 * @returns 命中的高亮类名；两者都不成立时返回空串，调用方据此退回各自的默认描边。
 */
export function nodeHighlightClass(selected?: boolean, related?: boolean): string {
  if (selected) return NODE_HIGHLIGHT_PRIMARY
  if (related) return NODE_HIGHLIGHT_RELATED
  return ''
}
