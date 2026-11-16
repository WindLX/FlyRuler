import { expect, test } from 'vitest'
import { formatIrValue, isComplexIrValue, previewDefaultValue } from '../../src/utils/payload'

test('inline state defaults render numeric values instead of the storage envelope', () => {
  const value = {
    __flyruler_payload__: 'inline_array',
    asset_key: 'state-default',
    checksum: 'internal-identity',
    dtype: 'float64',
    shape: [50],
    values: Array(50).fill(0),
  }
  expect(JSON.parse(formatIrValue(value))).toEqual(value.values)
  expect(previewDefaultValue(value)).toContain('0')
  expect(formatIrValue(value)).not.toContain('__flyruler_payload__')
})

test('inline scalar and matrix defaults retain their actual numeric shape', () => {
  const ref = (values: unknown) => ({ __flyruler_payload__: 'inline_array', values })
  expect(formatIrValue(ref(2.5))).toBe('2.5')
  expect(formatIrValue(ref([1, 2]))).toBe('[1,2]')
  expect(isComplexIrValue(ref([1, 2]))).toBe(false)
  expect(isComplexIrValue(ref(2.5))).toBe(false)
  expect(
    JSON.parse(
      formatIrValue(
        ref([
          [1, 2],
          [3, 4],
        ]),
      ),
    ),
  ).toEqual([
    [1, 2],
    [3, 4],
  ])
  expect(
    formatIrValue({ __flyruler_payload__: 'external_array', dtype: 'float64', shape: [50, 50] }),
  ).toBe('external array float64[50,50]')
})
