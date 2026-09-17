import { describe, expect, it } from 'vitest'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const pagesDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../pages')

function readPage(name) {
  return fs.readFileSync(path.join(pagesDir, name), 'utf8')
}

describe('订单管理与流程配置页面结构', () => {
  it('订单管理页包含截图式筛选、订单卡片和可导航标识', () => {
    const source = readPage('OrderListPage.vue')

    expect(source).toContain('filter-bar')
    expect(source).toContain('order-list-card')
    expect(source).toContain('询案号')
    expect(source).toContain('立项号')
    expect(source).toContain('lifecycle')
    expect(source).toContain('router.push')
  })

  it('流程配置页突出 PMC、ERP 同步和流转配置，不再包含审批配置', () => {
    const source = readPage('WorkflowConfigPage.vue')

    expect(source).toContain('pmc-config-card')
    expect(source).toContain('erp-sync-card')
    expect(source).toContain('sync-results-card')
    expect(source).toContain('plan_order_approved')
    expect(source).toContain('material_kitting_confirmed')
    expect(source).toContain('pmc_production_plan_released')
    expect(source).toContain("value: 'manual'")
    expect(source).toContain('NodeTransitionsEditor')
    expect(source).not.toContain('node-version-card')
    expect(source).not.toContain('showHistory')
    expect(source).not.toContain('doRevertNode')
    expect(source).not.toContain('confirmEditNode')
  })
})
