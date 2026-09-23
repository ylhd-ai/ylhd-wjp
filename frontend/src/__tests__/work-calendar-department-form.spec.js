import { describe, expect, it } from 'vitest'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const componentPath = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  '../components/WorkCalendarAdmin.vue',
)

describe('work calendar maintenance', () => {
  it('shows the calendar identifier as read-only system metadata', () => {
    const source = fs.readFileSync(componentPath, 'utf8')

    expect(source).toContain('\u7cfb\u7edf\u6807\u8bc6')
    expect(source).toContain(':disabled="true"')
  })

  it('does not expose department maintenance when node calendars are used', () => {
    const source = fs.readFileSync(componentPath, 'utf8')

    expect(source).toContain('\u4f8b\u5916\u65e5\u671f')
    expect(source).toContain('\u8282\u5047\u65e5')
    expect(source).not.toContain('getDepartments')
    expect(source).not.toContain('createDepartment')
    expect(source).not.toContain('departmentEditorVisible')
    expect(source).not.toContain('\u90e8\u95e8\u5f52\u5c5e')
  })
})