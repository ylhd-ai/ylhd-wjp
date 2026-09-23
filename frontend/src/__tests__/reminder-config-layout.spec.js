import { describe, expect, it } from 'vitest'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const frontendDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')

function readPage(name) {
  return fs.readFileSync(path.join(frontendDir, 'pages', name), 'utf8')
}

function readComponent(name) {
  return fs.readFileSync(path.join(frontendDir, 'components', name), 'utf8')
}

describe('时限与提醒预览风格布局', () => {
  it('提供页签、摘要卡片和提醒触发时间日志列', () => {
    const source = readPage('ReminderConfigPage.vue')

    expect(source).toContain('reminder-config-shell')
    expect(source).toContain('summary-grid')
    expect(source).toContain('config-tabs')
    expect(source).toContain('activeTab')
    expect(source).toContain('default-tab')
    expect(source).toContain('提醒触发时间')
  })

  it('将工作日历组织为摘要和按需展开的管理区域', () => {
    const source = readComponent('WorkCalendarAdmin.vue')

    expect(source).toContain('calendar-admin-shell')
    expect(source).toContain('calendar-summary')
    expect(source).toContain('例外日期')
  })
})
