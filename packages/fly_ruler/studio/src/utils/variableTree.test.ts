/**
 * 变量树工具的回归测试：列名解析、分组排序、过滤与展平。
 *
 * 变量树现在完全由 `metadata.columns` 在客户端推导，因此解析规则必须与
 * 运行时 loader 的 `_COL_PATTERN` 保持一致（`category:path[index]`）。
 */
import { describe, expect, it } from 'vitest'

import {
  buildCategoryTree,
  filterCategoryTree,
  flattenColumns,
  parseColumnName,
} from '@/utils/variableTree'

describe('parseColumnName', () => {
  it('splits category, name and index', () => {
    expect(parseColumnName('x:plant.position[0]')).toEqual({
      category: 'x',
      name: 'plant.position',
      index: '0',
    })
    expect(parseColumnName('y:position')).toEqual({ category: 'y', name: 'position' })
    expect(parseColumnName('p:A[1,0]')).toEqual({ category: 'p', name: 'A', index: '1,0' })
  })

  it('ignores system columns and columns without a category', () => {
    expect(parseColumnName('batch')).toBeNull()
    expect(parseColumnName('step')).toBeNull()
    expect(parseColumnName('time')).toBeNull()
    expect(parseColumnName('position')).toBeNull()
  })
})

describe('buildCategoryTree', () => {
  it('groups by category in canonical order and sorts variables by name', () => {
    const tree = buildCategoryTree([
      'batch',
      'time',
      'y:velocity',
      'x:x[1]',
      'x:x[0]',
      'y:position',
      'u:control',
    ])

    expect(tree.map((category) => category.category)).toEqual(['x', 'y', 'u'])
    expect(tree[0]!.groups).toHaveLength(1)
    expect(tree[0]!.groups[0]!.leaves.map((leaf) => leaf.column)).toEqual(['x:x[1]', 'x:x[0]'])
    expect(tree[1]!.groups.map((group) => group.name)).toEqual(['position', 'velocity'])
    expect(tree[1]!.columnCount).toBe(2)
  })

  it('keeps unknown categories after the canonical ones', () => {
    const tree = buildCategoryTree(['w:extra', 'y:position'])
    expect(tree.map((category) => category.category)).toEqual(['y', 'w'])
  })
})

describe('filterCategoryTree', () => {
  const tree = buildCategoryTree(['x:x[0]', 'y:position', 'y:velocity'])

  it('returns the tree unchanged for an empty keyword', () => {
    expect(filterCategoryTree(tree, '   ')).toBe(tree)
  })

  it('keeps only matching leaves and their parents', () => {
    const filtered = filterCategoryTree(tree, 'velocity')
    expect(filtered).toHaveLength(1)
    expect(filtered[0]!.category).toBe('y')
    expect(flattenColumns(filtered)).toEqual(['y:velocity'])
  })

  it('matches the full column name case-insensitively', () => {
    expect(flattenColumns(filterCategoryTree(tree, 'X:X[0]'))).toEqual(['x:x[0]'])
  })
})

describe('flattenColumns', () => {
  it('preserves tree order, keeping the original order inside a variable', () => {
    expect(flattenColumns(buildCategoryTree(['u:b', 'x:a[1]', 'x:a[0]']))).toEqual([
      'x:a[1]',
      'x:a[0]',
      'u:b',
    ])
  })
})
