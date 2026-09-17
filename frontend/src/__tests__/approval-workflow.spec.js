import { describe, expect, it } from 'vitest'
import { buildMenuOptions } from '../components/Layout.vue'
import orderDetailSource from '../pages/OrderDetailPage.vue?raw'
import layoutSource from '../components/Layout.vue?raw'

describe('continuous-flow order detail', () => {
  it('does not expose legacy approval navigation', () => {
    const keys = buildMenuOptions({ role: 'approver', canCreateOrders: false }).map(item => item.key)
    expect(keys).not.toContain('/approval')
    expect(keys).not.toContain('/approval-history')
    expect(keys).toContain('/transition-history')
  })

  it('uses the approved dark shell for the production application', () => {
    expect(layoutSource).toContain('app-sider-dark')
    expect(layoutSource).toContain('订单协同中心')
  })

  it('uses the confirmed material boundary and manual flow actions', () => {
    expect(orderDetailSource).toContain('资料汇总')
    expect(orderDetailSource).toContain('完成并流转')
    expect(orderDetailSource).toContain('驳回理由')
    expect(orderDetailSource).toContain('erp_order_submitted')
  })

  it('uses the reference detail layout rather than generic summary cards', () => {
    expect(orderDetailSource).toContain('status-banner')
    expect(orderDetailSource).toContain('stage-rail')
    expect(orderDetailSource).toContain('detail-grid')
  })

  it('uses the confirmed hero hierarchy and readable sidebar blocks', () => {
    expect(orderDetailSource).toContain('detail-hero')
    expect(orderDetailSource).toContain('current-status-banner')
    expect(orderDetailSource).toContain('detail-meta')
    expect(layoutSource).toContain('nav-caption')
    expect(layoutSource).toContain(':deep(.app-menu .n-menu-item-content)')
    expect(layoutSource).toContain(':deep(.app-menu .n-menu-item-content-header)')
  })

  it('uses a flowing phase rail and compact source badge', () => {
    expect(orderDetailSource).toContain('stage-flow-track')
    expect(orderDetailSource).toContain('stage-source-badge')
  })

  it('keeps online spreadsheet editing in the material area', () => {
    expect(orderDetailSource).toContain('InquiryExcelEditor')
    expect(orderDetailSource).toContain('在线编辑')
  })
})
