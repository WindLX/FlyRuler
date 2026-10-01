/**
 * 数值格式化工具：把统计量渲染成适合界面展示的短字符串。
 */

/**
 * 按量级选择格式：0 省略小数，接近整数取整，过大/过小用科学计数法，其余保留 2~6 位有效小数。
 *
 * @param value 待格式化数值。
 * @returns 展示字符串；非有限数返回 `'NaN'`。
 */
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

/**
 * 生成时间/数值范围标签，形如 `start - end`。
 */
export function formatRangeLabel(start: number, end: number): string {
  return `${formatNumericValue(start)} - ${formatNumericValue(end)}`
}
