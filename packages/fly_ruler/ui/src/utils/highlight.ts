// 本文件职责：集中定义选中/关联高亮的样式类，让 Graph 的流程图节点、边与 Plot 的图表卡
// 共用同一套强调色层级，避免各组件各写一份而逐渐漂移。

/** 主高亮（当前选中或悬停的对象）的样式：强调色描边 + 强调色外环 + 抬升阴影。 */
export const HIGHLIGHT_PRIMARY =
  'border-(--accent) ring-2 ring-(--accent-ring) shadow-(--shadow-elevated)'

/**
 * 关联高亮（与高亮项相连、但不是高亮项本身）的样式：比主高亮弱一档，但描边仍用可见的
 * 强调色，避免此前 `--accent-soft` 描边与默认灰边几乎无差别。
 */
export const HIGHLIGHT_RELATED = 'border-(--accent-muted) ring-2 ring-(--accent-halo)'

/**
 * 计算高亮类名。
 *
 * @param selected 是否为主高亮项。
 * @param related 是否为关联高亮项。
 * @returns 命中的高亮类名；两者都不成立时返回空串，调用方据此退回各自的默认描边。
 */
export function highlightClass(selected?: boolean, related?: boolean): string {
  if (selected) return HIGHLIGHT_PRIMARY
  if (related) return HIGHLIGHT_RELATED
  return ''
}

/** 画布节点高亮的历史名称，保留给既有调用方。 */
export const NODE_HIGHLIGHT_PRIMARY = HIGHLIGHT_PRIMARY
/** 画布关联高亮的历史名称，保留给既有调用方。 */
export const NODE_HIGHLIGHT_RELATED = HIGHLIGHT_RELATED
/** 画布节点高亮类名计算的历史名称，等价于 `highlightClass`。 */
export const nodeHighlightClass = highlightClass
