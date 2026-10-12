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

/** 字节单位的进位基数与单位表。 */
const BYTE_UNITS = ['B', 'KB', 'MB', 'GB', 'TB'] as const

/**
 * 把字节数格式化成便于阅读的短字符串。
 *
 * @param bytes 字节数；非有限数或负数按 `0 B` 处理。
 * @returns 形如 `1.4 MB` 的展示字符串。
 */
export function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) {
    return '0 B'
  }

  let value = bytes
  let unit = 0
  while (value >= 1024 && unit < BYTE_UNITS.length - 1) {
    value /= 1024
    unit += 1
  }

  const digits = value >= 100 || unit === 0 ? 0 : 1
  return `${value.toFixed(digits)} ${BYTE_UNITS[unit]}`
}
