import { describe, expect, it } from 'vitest'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const componentPath = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  '../components/WorkCalendarAdmin.vue',
)

describe('work calendar and department forms', () => {
  it('shows the calendar identifier as read-only system metadata', () => {
    const source = fs.readFileSync(componentPath, 'utf8')

    expect(source).toContain('\u7cfb\u7edf\u6807\u8bc6')
    expect(source).toContain(':disabled="true"')
  })

  it('uses an in-page department form instead of browser prompts', () => {
    const source = fs.readFileSync(componentPath, 'utf8')

    expect(source).toContain('departmentEditorVisible')
    expect(source).toContain('\u9ed8\u8ba4\u5de5\u4f5c\u65e5\u5386')
    expect(source).toContain('openDepartmentEditor')
    expect(source).not.toContain('createDepartmentByPrompt')
    expect(source).not.toContain("window.prompt('\u8bf7\u8f93\u5165\u90e8\u95e8\u7f16\u7801')")
  })
})