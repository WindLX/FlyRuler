/**
 * 变量树工具：把记录列名契约 `category:path[index]` 解析成「类别 → 变量 → 分量」三级结构。
 *
 * 数据源卡在拿到 `/api/catalog` 的 `metadata.columns` 后即可在前端直接渲染变量树，
 * 无需等待 `/api/catalog/structure`；解析规则与服务端 `buildVariableTree`
 * （`packages/fly_ruler/plot/server/data.ts`）以及运行时列名契约
 * （`packages/fly_ruler/python/fly_ruler_std/runtime/record/loader.py`）保持一致。
 */

/** 记录里由运行时写入的系统列，不属于变量树。 */
export const SYSTEM_COLUMNS: ReadonlySet<string> = new Set(['batch', 'step', 'time'])

/** 变量树上的一个叶子，即一条可加入图表的曲线列。 */
export interface VariableLeaf {
  /** 完整列名，形如 `x:plant.position[0]`。 */
  column: string
  /** 下标片段，形如 `[0]`；标量变量没有该字段。 */
  index?: string
}

/** 变量树上的一个变量，可能带多个分量叶子。 */
export interface VariableGroup {
  /** 变量全名，形如 `position` 或 `plant.position`。 */
  name: string
  /** 该变量的全部分量；标量变量只有一个叶子。 */
  leaves: VariableLeaf[]
}

/** 变量树上的一个类别分组（`x`/`xd`/`y`/`u`/`p`/`effect` 或自定义类别）。 */
export interface CategoryGroup {
  /** 类别名，取自列名冒号前的片段。 */
  category: string
  /** 该类别下的变量。 */
  groups: VariableGroup[]
  /** 该类别下的叶子总数。 */
  columnCount: number
}

/** 已知类别的展示顺序；未知类别排在最后并按字典序排列。 */
const CATEGORY_ORDER = ['x', 'xd', 'y', 'u', 'p', 'effect'] as const

/** 列名解析正则，与运行时 loader 的 `_COL_PATTERN` 等价。 */
const COLUMN_PATTERN = /^([^:]+):(.+?)(?:\[([^[\]]*)\])?$/

/**
 * 解析单个列名。
 *
 * @param column 完整列名，形如 `x:plant.position[0]`。
 * @returns 类别、变量名与可选下标片段；系统列或不含冒号的列返回 `null`。
 */
export function parseColumnName(
  column: string,
): { category: string; name: string; index?: string } | null {
  if (SYSTEM_COLUMNS.has(column)) {
    return null
  }

  const matched = COLUMN_PATTERN.exec(column)
  if (!matched) {
    return null
  }

  const category = matched[1]
  const name = matched[2]
  const index = matched[3]
  if (!category || !name) {
    return null
  }

  return index === undefined || index === '' ? { category, name } : { category, name, index }
}

/**
 * 统计各类别的排序权重：已知类别按 `CATEGORY_ORDER`，其余排在后面。
 *
 * @param category 类别名。
 * @returns 可比较的数值权重。
 */
function categoryRank(category: string): number {
  const known = CATEGORY_ORDER.indexOf(category as (typeof CATEGORY_ORDER)[number])
  return known === -1 ? CATEGORY_ORDER.length : known
}

/**
 * 由列名列表构建变量树。
 *
 * @param columns 记录列名列表，系统列会被自动跳过。
 * @returns 按类别分组、类别内按变量名排序的树；同一变量下的多个分量按原始列名顺序排列。
 */
export function buildCategoryTree(columns: string[]): CategoryGroup[] {
  const categories = new Map<string, Map<string, VariableLeaf[]>>()

  for (const column of columns) {
    const parsed = parseColumnName(column)
    if (!parsed) {
      continue
    }

    const groups = categories.get(parsed.category) ?? new Map<string, VariableLeaf[]>()
    const leaves = groups.get(parsed.name) ?? []
    leaves.push(parsed.index === undefined ? { column } : { column, index: parsed.index })
    groups.set(parsed.name, leaves)
    categories.set(parsed.category, groups)
  }

  return [...categories.entries()]
    .map(([category, groups]) => {
      const sortedGroups = [...groups.entries()]
        .map(([name, leaves]) => ({ name, leaves }))
        .sort((left, right) => left.name.localeCompare(right.name))
      return {
        category,
        groups: sortedGroups,
        columnCount: sortedGroups.reduce((total, group) => total + group.leaves.length, 0),
      }
    })
    .sort((left, right) => {
      const rank = categoryRank(left.category) - categoryRank(right.category)
      return rank !== 0 ? rank : left.category.localeCompare(right.category)
    })
}

/**
 * 按关键字过滤变量树，保留命中的叶子以及它们所属的分组与类别。
 *
 * 关键字为空时返回原树的浅拷贝，便于调用方无分支消费。
 *
 * @param tree 待过滤的变量树。
 * @param keyword 关键字，匹配变量名或完整列名（不区分大小写）。
 * @returns 过滤后的变量树。
 */
export function filterCategoryTree(tree: CategoryGroup[], keyword: string): CategoryGroup[] {
  const needle = keyword.trim().toLowerCase()
  if (!needle) {
    return tree
  }

  return tree
    .map((category) => {
      const groups = category.groups
        .map((group) => {
          const hitGroup = group.name.toLowerCase().includes(needle)
          const leaves = hitGroup
            ? group.leaves
            : group.leaves.filter((leaf) => leaf.column.toLowerCase().includes(needle))
          return { name: group.name, leaves }
        })
        .filter((group) => group.leaves.length > 0)

      return {
        category: category.category,
        groups,
        columnCount: groups.reduce((total, group) => total + group.leaves.length, 0),
      }
    })
    .filter((category) => category.groups.length > 0)
}

/**
 * 展平变量树里的全部叶子列名。
 *
 * @param tree 变量树。
 * @returns 按树顺序排列的完整列名列表。
 */
export function flattenColumns(tree: CategoryGroup[]): string[] {
  return tree.flatMap((category) =>
    category.groups.flatMap((group) => group.leaves.map((leaf) => leaf.column)),
  )
}
