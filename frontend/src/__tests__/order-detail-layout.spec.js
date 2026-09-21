import { describe, expect, it } from 'vitest'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const testDir = path.dirname(fileURLToPath(import.meta.url))
const pageSource = fs.readFileSync(path.resolve(testDir, '../pages/OrderDetailPage.vue'), 'utf8')

describe('order detail layout', () => {
  it('shows phase, node, and status as colored labels below the project number', () => {
    expect(pageSource).toContain('detail-status-tags')
    expect(pageSource).toContain('当前阶段：')
    expect(pageSource).toContain('当前节点：')
    expect(pageSource).toContain('状态：')
    expect(pageSource).toContain('detail-status-tag stage-node')
    expect(pageSource).not.toContain('detail-status-tag node')
  })

  it('keeps the detail fields in one card without the duplicated overview banner', () => {
    expect(pageSource).toContain('detail-summary-grid')
    expect(pageSource).toContain('order.inquiry_no')
    expect(pageSource).not.toMatch(/<div class="detail-meta"/)
    expect(pageSource).not.toMatch(/<div class="current-status-banner/)
  })
})
