/**
 * 把 `category:path[index]` 列名与曲线键渲染成界面标签：拆分路径片段、压缩中间层级、
 * 并提供完整/紧凑/短标签三种展示形式。
 */
import type { CurveKey, CurveRef } from '@/types'
import { selectionFromCurveKey } from '@/utils/workspace'

/** 压缩上下文片段之间的分隔符。 */
const COMPACT_SEPARATOR = ' / '

/** 单条列名路径的展示形态。 */
export interface PathDisplay {
  /** 原始完整路径。 */
  full: string
  /** 末级片段。 */
  leaf: string
  /** 上级上下文（过长时中间用 `...` 省略）。 */
  context: string
  /** 上下文与末级拼接的紧凑形式。 */
  compact: string
  /** 拆分后的全部片段。 */
  segments: string[]
}

/** 单条曲线的展示形态。 */
export interface CurveDisplay {
  /** 曲线唯一键。 */
  curveKey: CurveKey
  /** 数据源 id。 */
  sourceId: string
  /** 数据源标签。 */
  sourceLabel: string
  /** 批次标签，形如 `B0`。 */
  batchLabel: string
  /** 列名路径展示。 */
  path: PathDisplay
  /** 完整标签，优先使用曲线的自定义别名。 */
  fullLabel: string
}

/**
 * 解析列名路径为展示结构。
 *
 * @param value 列名，`null`/`undefined` 按空字符串处理。
 * @returns 拆分后的路径展示对象。
 */
export function formatPathDisplay(value: string | null | undefined): PathDisplay {
  const full = value?.trim() ?? ''
  const segments = splitPathSegments(full)
  const leaf = segments[segments.length - 1] ?? full
  const context = compactContext(segments.slice(0, -1))
  return {
    full,
    leaf,
    context,
    compact: context ? `${context}${COMPACT_SEPARATOR}${leaf}` : leaf,
    segments,
  }
}

/**
 * 组合曲线键与可选的曲线引用，得到完整展示信息。
 *
 * @param curveKey 曲线唯一键；`curveRef` 缺失时从中反解 `sourceId`/`batch`/`column`。
 * @param curveRef 已加载的曲线引用，可提供自定义别名。
 * @returns 曲线展示对象。
 */
export function formatCurveDisplay(curveKey: CurveKey, curveRef?: CurveRef | null): CurveDisplay {
  const selection = curveRef
    ? {
        sourceId: curveRef.sourceId,
        batch: curveRef.batch,
        column: curveRef.column,
      }
    : selectionFromCurveKey(curveKey)
  const sourceId = selection?.sourceId ?? ''
  const batch = selection?.batch
  const column = selection?.column ?? curveKey
  const batchLabel = Number.isInteger(batch) ? `B${batch}` : 'B?'
  const path = formatPathDisplay(column)

  return {
    curveKey,
    sourceId,
    sourceLabel: sourceId || curveRef?.sourceId || 'Source',
    batchLabel,
    path,
    fullLabel:
      curveRef?.defaultLabel ?? (sourceId ? `[${sourceId}] ${batchLabel} · ${column}` : curveKey),
  }
}

/**
 * 生成图例用的短标签：`末级片段 · 批次 · 数据源`。
 */
export function formatCurveShortLabel(curveKey: CurveKey, curveRef?: CurveRef | null): string {
  const display = formatCurveDisplay(curveKey, curveRef)
  return [display.path.leaf, display.batchLabel, display.sourceLabel].filter(Boolean).join(' · ')
}

/** 按 `::`、`.`、`:`、`/`、`\` 拆分路径片段并去掉空片段。 */
function splitPathSegments(value: string): string[] {
  return value
    .replace(/::/g, '.')
    .split(/[.:/\\]/)
    .map((segment: string) => segment.trim())
    .filter(Boolean)
}

/** 压缩上下文：不超过 3 段时全保留，否则保留首段与末两段。 */
function compactContext(segments: string[]): string {
  if (segments.length <= 3) {
    return segments.join(COMPACT_SEPARATOR)
  }

  return [segments[0], '...', ...segments.slice(-2)].join(COMPACT_SEPARATOR)
}
