// 模块职责：展示 IR 默认值。内联载荷展示数值，外置载荷展示摘要，不暴露存储信封。

/** 外部数值载荷引用；带 `__flyruler_payload__` 标记的对象即为该类型。 */
export interface ExternalPayloadRef {
  /** 判别标记，固定为 `external_array`。 */
  __flyruler_payload__: 'external_array'
  /** 载荷种类，由 core 定义。 */
  kind?: string
  /** 载荷在产物中的路径。 */
  path?: string
  /** 载荷在块中的角色，例如参数或资源。 */
  role?: string
  /** 资源键，用于在 `assets:` 下定位。 */
  asset_key?: string
  /** 数组形状。 */
  shape?: number[]
  /** 数值类型名。 */
  dtype?: string
  /** 元素数。 */
  size?: number
  /** 内容摘要，用于核对。 */
  checksum?: string
  /** core 或编译期给出的可读摘要，优先用于展示。 */
  summary?: string
}

/** 内联数值载荷；values 保留标量、向量或矩阵的原始形状。 */
interface InlinePayloadRef {
  __flyruler_payload__: 'inline_array'
  values: unknown
}

/** 判断值是否为携带实际数值的内联载荷。 */
function isInlinePayloadRef(value: unknown): value is InlinePayloadRef {
  return (
    typeof value === 'object' &&
    value !== null &&
    '__flyruler_payload__' in value &&
    value.__flyruler_payload__ === 'inline_array' &&
    'values' in value
  )
}

/**
 * 判断任意 IR 值是否为外部数值载荷引用。
 *
 * @param value 待判断的 IR 值。
 * @returns 是 `external_array` 引用时为 `true`。
 */
export function isExternalPayloadRef(value: unknown): value is ExternalPayloadRef {
  return (
    typeof value === 'object' &&
    value !== null &&
    '__flyruler_payload__' in value &&
    (value as Record<string, unknown>).__flyruler_payload__ === 'external_array'
  )
}

/**
 * 把外部载荷引用格式化成一行可读说明，优先使用 `summary`，否则拼出
 * `external array <dtype>[shape] -> assets:<key>`。
 *
 * @param value 外部载荷引用。
 * @returns 供界面展示的单行文本。
 */
export function formatPayloadRef(value: ExternalPayloadRef): string {
  if (value.summary) return value.summary
  const dtype = value.dtype ?? 'array'
  const shape = value.shape ? `[${value.shape.join(',')}]` : ''
  const key = value.asset_key ? ` -> assets:${value.asset_key}` : ''
  return `external array ${dtype}${shape}${key}`
}

/**
 * 为参数默认值生成简短预览：外部载荷走 `formatPayloadRef`，短数组内联展示，
 * 长数组显示前三个元素，普通对象折叠为 `inline default`，其余转成字符串。
 *
 * @param value 任意默认值。
 * @returns 单行预览文本；`undefined` 返回空串。
 */
export function previewDefaultValue(value: unknown): string {
  if (value === undefined) return ''
  if (isInlinePayloadRef(value)) return previewDefaultValue(value.values)
  if (isExternalPayloadRef(value)) return formatPayloadRef(value)
  if (Array.isArray(value)) {
    const values: unknown[] = value.flat()
    return values.length > 3
      ? `[${values
          .slice(0, 3)
          .map((item) => JSON.stringify(item))
          .join(', ')}, …]`
      : JSON.stringify(value)
  }
  if (typeof value === 'object' && value !== null) return 'inline default'
  return String(value)
}

/**
 * 把任意 IR 值格式化成可展示文本：外部载荷引用走摘要，标量取字符串原值，
 * 内联载荷只格式化 values，数组与普通对象走缩进 JSON。
 *
 * @param value 任意 IR 值。
 * @returns 供界面展示的文本。
 */
export function formatIrValue(value: unknown): string {
  if (isInlinePayloadRef(value)) return formatIrValue(value.values)
  if (value === undefined) return 'undefined'
  if (value === null) return 'null'
  if (isExternalPayloadRef(value)) return formatPayloadRef(value)
  if (typeof value === 'string') return value
  if (typeof value === 'number' || typeof value === 'boolean') {
    return String(value)
  }
  return JSON.stringify(value, null, isComplexIrValue(value) ? 2 : undefined)
}

/**
 * 判断 IR 值是否需要多行折叠展示。
 *
 * @param value 任意 IR 值。
 * @returns 长数组、矩阵或对象为 `true`；短向量与外部载荷摘要按单行展示。
 */
export function isComplexIrValue(value: unknown): boolean {
  if (isInlinePayloadRef(value)) return isComplexIrValue(value.values)
  if (isExternalPayloadRef(value)) return false
  if (Array.isArray(value)) {
    return value.length > 3 || value.some((item) => typeof item === 'object' && item !== null)
  }
  return typeof value === 'object' && value !== null
}

/** 数值数组超过12个元素时先显示短预览，用户可展开完整数值。 */
export function isExpandableIrValue(value: unknown): boolean {
  if (isInlinePayloadRef(value)) return isExpandableIrValue(value.values)
  return Array.isArray(value) && value.flat().length > 12
}
