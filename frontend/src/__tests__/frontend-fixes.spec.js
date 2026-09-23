import { describe, it, expect, vi, afterEach } from 'vitest'
import { mount } from '@vue/test-utils'
import OrderTable from '../components/OrderTable.vue'
import { canAccessRoute } from '../router/index.js'
import { buildMenuOptions } from '../components/Layout.vue'
import * as dashboardApi from '../api/dashboard.js'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

describe('frontend regression fixes', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('blocks non-admin users from admin-only routes', () => {
    const route = { meta: { role: 'admin' } }

    expect(canAccessRoute(route, { role: 'viewer' })).toBe(false)
    expect(canAccessRoute(route, { role: 'unknown' })).toBe(false)
    expect(canAccessRoute(route, { role: 'admin' })).toBe(true)
  })

  it('does not show user management to viewers', () => {
    const menu = buildMenuOptions({
      isAdmin: false,
      role: 'viewer',
      isApprover: true,
    })

    expect(menu.map(item => item.key)).not.toContain('/users')
  })

  it('derives observer menu permissions from role instead of reactive truthiness', () => {
    const menu = buildMenuOptions({
      isAdmin: { value: false },
      role: 'viewer',
      isApprover: { value: true },
    })

    expect(menu.map(item => item.key)).not.toContain('/users')
    expect(menu.map(item => item.key)).not.toContain('/workflow-config')
  })

  it('allows OrderTable pagination=false without Vue prop warnings', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {})

    mount(OrderTable, {
      props: {
        columns: [],
        data: [],
        pagination: false,
        loading: false,
      },
    })

    expect(warn).not.toHaveBeenCalledWith(expect.stringContaining('Invalid prop'))
  })

  it('does not expose the unimplemented dashboard trend API', () => {
    expect('getTrend' in dashboardApi).toBe(false)
  })

  it('keeps the dashboard free of the removed chart tables', () => {
    const pagePath = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../pages/DashboardPage.vue')
    const source = fs.readFileSync(pagePath, 'utf8')

    expect(source).not.toContain('<n-data-table')
    expect(source).not.toContain('echarts/core')
  })

  it('removes narrow page containers and duplicated entry points', () => {
    const readPage = (name) => fs.readFileSync(
      path.resolve(path.dirname(fileURLToPath(import.meta.url)), `../pages/${name}`),
      'utf8',
    )

    expect(fs.readFileSync(path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../components/Layout.vue'), 'utf8'))
      .not.toContain('header-title')
    expect(readPage('DashboardPage.vue')).not.toContain('prototype-notice')
    expect(readPage('DashboardPage.vue')).not.toContain('max-width: 1200px')
    expect(readPage('OrderListPage.vue')).not.toContain('鏂板缓璇㈡')
    expect(readPage('OrderListPage.vue')).not.toContain('max-width: 1180px')
    expect(readPage('OrderCreatePage.vue')).toContain('width: min(100%, 760px)')
    expect(readPage('OrderCreatePage.vue')).toContain('justify="center"')
    expect(readPage('OrderCreatePage.vue')).toContain('.n-card-header')
    expect(readPage('OrderDetailPage.vue')).not.toContain('max-width:1160px')
  })

  it('surfaces order list query failures instead of silently showing an empty table', () => {
    const source = fs.readFileSync(
      path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../pages/OrderListPage.vue'),
      'utf8',
    )

    expect(source).toContain("useMessage")
    expect(source).toContain("message.error(error.response?.data?.detail || '订单查询失败，请检查数据库迁移状态')")
  })

  it('renders versioned rules for every stage instead of PMC-only approval controls', () => {
    const source = fs.readFileSync(
      path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../pages/WorkflowConfigPage.vue'),
      'utf8',
    )

    expect(source).toContain('getStageConfigs')
    expect(source).toContain('updateStageConfig')
    expect(source).toContain('reject_target_stage_codes')
    expect(source).not.toContain('NodeTransitionsEditor')
    expect(source).not.toContain('pmcStageAssignees')
    expect(source).not.toContain('立即同步')
  })

  it('adds the standalone SLA and reminder page through the planned admin API', () => {
    const apiSource = fs.readFileSync(
      path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../api/config.js'),
      'utf8',
    )
    const pageSource = fs.readFileSync(
      path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../pages/ReminderConfigPage.vue'),
      'utf8',
    )

    expect(apiSource).toContain("getSlaRules")
    expect(apiSource).toContain("updateSlaRule")
    expect(apiSource).toContain("getReminderLogs")
    expect(pageSource).toContain('当前按工作日历计算时限，默认工作时间为 08:00-12:00、13:00-18:00，午休时间不计入时限。')
    expect(pageSource).toContain('getReminderLogs')
    expect(pageSource).toContain('reminder_type === \'overdue\'')
    expect(pageSource).toContain('deadline_at')
    expect(pageSource).toContain('assignees')
    expect(pageSource).toContain('statusLabel')
    expect(pageSource).not.toContain('创建时间')
    expect(pageSource).not.toContain('Outbox 状态')
  })

  it('keeps WeCom integration out of the admin UI and hints it in the workflow config page', () => {
    const userSource = fs.readFileSync(
      path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../pages/UserManagementPage.vue'),
      'utf8',
    )
    const routerSource = fs.readFileSync(
      path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../router/index.js'),
      'utf8',
    )
    const layoutSource = fs.readFileSync(
      path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../components/Layout.vue'),
      'utf8',
    )
    const workflowSource = fs.readFileSync(
      path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../pages/WorkflowConfigPage.vue'),
      'utf8',
    )
    const dashboardSource = fs.readFileSync(
      path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../pages/DashboardPage.vue'),
      'utf8',
    )

    expect(userSource).not.toContain('syncUsersApi')
    expect(userSource).not.toContain('同步企微用户')
    expect(userSource).toContain('负责节点')
    expect(routerSource).toContain("path: 'reminder-config'")
    expect(routerSource).toContain("path: 'developer/erp-config'")
    expect(routerSource).not.toContain('wecom-integration')
    expect(routerSource).not.toContain('WeComIntegrationPage')
    expect(layoutSource).toContain('时限与提醒')
    expect(layoutSource).toContain('ERP配置状态')
    expect(layoutSource).not.toContain('企微接入')
    expect(layoutSource).toContain("label: '业务管理'")
    expect(layoutSource).not.toContain("type: 'group'")
    expect(workflowSource).toContain('ERP 状态已接入系统')
    expect(workflowSource).toContain('不显示')
    expect(workflowSource).not.toContain('待接入')
    expect(workflowSource).not.toContain('系统自动')
    expect(workflowSource).not.toContain('仅查看')
    expect(workflowSource).toContain('允许在线编辑')
    expect(dashboardSource).not.toContain('当前未接入真实 ERP')
    expect(() => fs.accessSync(
      path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../pages/WeComIntegrationPage.vue'),
    )).toThrow()
  })
})
