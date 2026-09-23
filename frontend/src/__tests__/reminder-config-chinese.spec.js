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

describe('reminder page Chinese labels', () => {
  it('uses Chinese labels for calendar import and timezone display', () => {
    const source = readComponent('WorkCalendarAdmin.vue')

    expect(source).toContain('导入表格文件')
    expect(source).toContain('中国上海时区')
    expect(source).toContain('请输入类型：节假日、调休工作日或特殊班次')
  })

  it('uses a Chinese label for calendar batch import guidance', () => {
    const source = readPage('ReminderConfigPage.vue')

    expect(source).toContain('导入表格文件批量调整')
  })
})
