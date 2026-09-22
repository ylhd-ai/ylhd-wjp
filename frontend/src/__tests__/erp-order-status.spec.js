import fs from 'node:fs'
import path from 'node:path'
import { describe, expect, it } from 'vitest'
import { fileURLToPath } from 'node:url'

const pageSource = fs.readFileSync(
  path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../pages/OrderDetailPage.vue'),
  'utf8',
)

describe('ERP 订单状态展示', () => {
  it('uses Chinese labels for Kingdee document status codes', () => {
    expect(pageSource).toContain('erpDocumentStatusLabel(c.document_status)')
    expect(pageSource).toContain("C: '已审核'")
    expect(pageSource).toContain("A: '暂存'")
    expect(pageSource).toContain("B: '创建'")
    expect(pageSource).toContain("D: '重新审核'")
    expect(pageSource).toContain("E: '已关闭'")
    expect(pageSource).toContain("Z: '作废'")
  })

  it('keeps an unknown ERP code visible for troubleshooting', () => {
    expect(pageSource).toContain("[normalized] || status || '—'")
  })
})
