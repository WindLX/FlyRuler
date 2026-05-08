export function formatNumericValue(value: number): string {
  if (!Number.isFinite(value)) {
    return 'NaN'
  }

  if (Math.abs(value) < 1e-12) {
    return '0'
  }

  if (Math.abs(value - Math.round(value)) < 1e-9) {
    return `${Math.round(value)}`
  }

  const abs = Math.abs(value)
  if (abs >= 1e6 || abs < 1e-4) {
    return value.toExponential(4)
  }

  if (abs >= 1000) {
    return value.toFixed(2).replace(/\.?0+$/, '')
  }

  if (abs >= 1) {
    return value.toFixed(4).replace(/\.?0+$/, '')
  }

  return value.toFixed(6).replace(/\.?0+$/, '')
}

export function formatRangeLabel(start: number, end: number): string {
  return `${formatNumericValue(start)} - ${formatNumericValue(end)}`
}
