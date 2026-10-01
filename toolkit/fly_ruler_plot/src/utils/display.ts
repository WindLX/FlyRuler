import type { CurveKey, CurveRef } from '@/types'
import { selectionFromCurveKey } from '@/utils/workspace'

const COMPACT_SEPARATOR = ' / '

export interface PathDisplay {
  full: string
  leaf: string
  context: string
  compact: string
  segments: string[]
}

export interface CurveDisplay {
  curveKey: CurveKey
  sourceId: string
  sourceLabel: string
  batchLabel: string
  path: PathDisplay
  fullLabel: string
}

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

export function formatCurveShortLabel(curveKey: CurveKey, curveRef?: CurveRef | null): string {
  const display = formatCurveDisplay(curveKey, curveRef)
  return [display.path.leaf, display.batchLabel, display.sourceLabel].filter(Boolean).join(' · ')
}

function splitPathSegments(value: string): string[] {
  return value
    .replace(/::/g, '.')
    .split(/[.:/\\]/)
    .map((segment: string) => segment.trim())
    .filter(Boolean)
}

function compactContext(segments: string[]): string {
  if (segments.length <= 3) {
    return segments.join(COMPACT_SEPARATOR)
  }

  return [segments[0], '...', ...segments.slice(-2)].join(COMPACT_SEPARATOR)
}
