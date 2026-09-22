import { describe, expect, it } from 'vitest'
import { parseDateTime } from '../utils/time.js'

describe('date time parsing', () => {
  it('treats database timestamps without an offset as UTC', () => {
    expect(parseDateTime('2026-09-22T11:17:00').getTime()).toBe(
      new Date('2026-09-22T11:17:00Z').getTime(),
    )
  })

  it('preserves timestamps that already include an offset', () => {
    expect(parseDateTime('2026-09-22T11:17:00+08:00').getTime()).toBe(
      new Date('2026-09-22T03:17:00Z').getTime(),
    )
  })
})
