import { describe, expect, it } from 'vitest'
import { buildMenuOptions } from '../components/Layout.vue'
import router from '../router/index.js'
import orderDetailSource from '../pages/OrderDetailPage.vue?raw'
import layoutSource from '../components/Layout.vue?raw'
import workflowConfigSource from '../pages/WorkflowConfigPage.vue?raw'
import userManagementSource from '../pages/UserManagementPage.vue?raw'
import dashboardSource from '../pages/DashboardPage.vue?raw'
import ordersApiSource from '../api/orders.js?raw'
import constantsSource from '../utils/constants.js?raw'

describe('continuous-flow order detail', () => {
  it('does not expose approval navigation or routes', () => {
    const keys = buildMenuOptions({ role: 'viewer', canCreateOrders: false }).map(item => item.key)
    expect(keys).not.toContain('/approval')
    expect(keys).not.toContain('/approval-history')
    expect(keys).toContain('/transition-history')
    expect(router.getRoutes().map(route => route.path)).not.toContain('/approval')
    expect(router.getRoutes().map(route => route.path)).not.toContain('/approval-history')
    expect(router.getRoutes().some(route => route.redirect === '/dashboard')).toBe(true)
  })

  it('removes approval configuration and role wording from user-facing admin pages', () => {
    expect(workflowConfigSource).not.toContain('node-version-card')
    expect(workflowConfigSource).not.toContain('showHistory')
    expect(workflowConfigSource).not.toContain('doRevertNode')
    expect(workflowConfigSource).not.toContain('confirmEditNode')
    expect(userManagementSource).not.toContain('审批人')
    expect(userManagementSource).toContain('普通用户')
    expect(dashboardSource).toContain('normalizeActivityLabel')
    expect(dashboardSource).not.toContain("\${item.inquiry_no || '订单'} \${item.event_label || '状态更新'}")
  })

  it('does not retain approval API wrappers, approval role values, or pending-approval contract names', () => {
    expect(ordersApiSource).not.toContain('myWorkflowTasks')
    expect(ordersApiSource).not.toContain('getAllowedTargets')
    expect(userManagementSource).not.toContain('审批人')
    expect(dashboardSource).not.toContain("\${item.inquiry_no || '订单'} \${item.event_label || '状态更新'}")
    expect(constantsSource).not.toContain('pending_approval')
    expect(dashboardSource).not.toContain('pending_tasks')
    expect(dashboardSource).toContain('stage_overdue')
    expect(constantsSource).toContain('pending_tasks')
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
