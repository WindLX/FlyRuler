import { expect } from 'vitest'

export function assert(value: unknown, message?: string): asserts value {
  expect(Boolean(value), message).toBe(true)
}
export function assertEquals<T>(actual: T, expected: unknown, message?: string): void {
  expect(actual, message).toEqual(expected)
}
export function assertLess(actual: number, expected: number, message?: string): void {
  expect(actual, message).toBeLessThan(expected)
}
