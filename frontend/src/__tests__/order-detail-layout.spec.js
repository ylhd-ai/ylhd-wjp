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

  it('shows the complete transition history in a bounded scroll area with the operator', () => {
    expect(pageSource).toContain('v-for="item in history"')
    expect(pageSource).not.toContain('history.slice(0, 5)')
    expect(pageSource).toContain('item.operator_name')
    expect(pageSource).toContain('history-scroll')
  })

  it('uses a left-aligned outlined pill for returning to the order list', () => {
    expect(pageSource).toContain('back-link')
    expect(pageSource).toContain('border-radius:999px')
    expect(pageSource).toContain('justify-self:start')
  })

  it('hides purchase requisitions and shows the ERP document creator', () => {
    expect(pageSource).toContain('visibleSupplyDocuments')
    expect(pageSource).toContain("doc.document_kind !== 'purchase_requisition'")
    expect(pageSource).toContain('创建人')
    expect(pageSource).toContain("doc.creator_name || '—'")
    expect(pageSource).toContain('v-for="doc in visibleSupplyDocuments"')
  })

  it('replaces the material shortcut with creator-or-admin basic info editing', () => {
    expect(pageSource).toContain('信息修改')
    expect(pageSource).toContain('can_edit_basic_info')
    expect(pageSource).toContain('updateOrderBasicInfo')
    expect(pageSource).toContain('customerNameDraft')
    expect(pageSource).toContain('customerLevelDraft')
    expect(pageSource).toContain('quantityDraft')
    expect(pageSource).not.toContain('查看资料')
  })

  it('hides ERP material details at and after material kitting confirmation', () => {
    expect(pageSource).toContain('showErpMaterialDetails')
    expect(pageSource).toContain("stage.code === 'material_kitting_confirmed'")
    expect(pageSource).toContain("stage.code === 'supply_orders_released'")
    expect(pageSource).toContain('currentIndex >= supplyOrdersIndex')
    expect(pageSource).toContain('v-if="showErpMaterialDetails && visibleSupplyDocuments.length"')
    expect(pageSource).toContain('v-else-if="showErpMaterialDetails"')
  })

  it('shows every phase and node as completed after the order is completed', () => {
    expect(pageSource).toContain("order.value?.status === 'completed'")
    expect(pageSource).toContain("state: 'done'")
    expect(pageSource).toContain('if (isOrderCompleted.value) return \'done\'')
  })

  it('requires confirmation before pausing or terminating an order', () => {
    expect(pageSource).toContain('@click="confirmLifecycle(\'pause\')"')
    expect(pageSource).toContain('@click="confirmLifecycle(\'terminate\')"')
    expect(pageSource).toContain('function confirmLifecycle(action)')
    expect(pageSource).toContain('onPositiveClick: () => changeLifecycle(action)')
  })
})
