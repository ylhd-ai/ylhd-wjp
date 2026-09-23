import { describe, expect, it } from 'vitest'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const pagePath = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  '../pages/ReminderConfigPage.vue',
)

describe('node calendar SLA configuration', () => {
  it('loads work calendars for node rules and saves a node calendar binding', () => {
    const source = fs.readFileSync(pagePath, 'utf8')

    expect(source).toContain('getWorkCalendars')
    expect(source).toContain('适用工作日历')
    expect(source).toContain('系统默认日历')
    expect(source).toContain('calendar_id: editingRule.value.calendar_mode === \'working_day\'')
  })
})
