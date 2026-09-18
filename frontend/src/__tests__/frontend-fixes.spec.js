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
    expect(canAccessRoute(route, { role: 'approver' })).toBe(false)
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
    expect(readPage('OrderListPage.vue')).not.toContain('新建询案')
    expect(readPage('OrderListPage.vue')).not.toContain('max-width: 1180px')
    expect(readPage('OrderCreatePage.vue')).toContain('width: min(100%, 760px)')
    expect(readPage('OrderCreatePage.vue')).toContain('justify="center"')
    expect(readPage('OrderCreatePage.vue')).toContain('.n-card-header')
    expect(readPage('OrderDetailPage.vue')).not.toContain('max-width:1160px')
  })

  it('normalizes inquiry history statuses before showing business labels', () => {
    const source = fs.readFileSync(
      path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../pages/EntryHistoryPage.vue'),
      'utf8',
    )

    expect(source).toContain('normalizeLifecycleStatus')
    expect(source).toContain('entryStatusLabel')
    expect(source).toContain("replace(/[\\s-]+/g, '_')")
    expect(source).toContain('entryStatusLabel(normalizeLifecycleStatus(row.status))')
  })

  it('renders versioned rules for every stage instead of PMC-only approval controls', () => {
    const source = fs.readFileSync(
      path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../pages/WorkflowConfigPage.vue'),
      'utf8',
    )

    expect(source).toContain('getWorkflowDraft')
    expect(source).toContain('publishWorkflowDraft')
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
    expect(pageSource).toContain('法定节假日历待接入，当前按自然日计算')
    expect(pageSource).toContain('getReminderLogs')
  })

  it('renders WeCom prerequisites without secrets or a sync action', () => {
    const source = fs.readFileSync(
      path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../pages/WeComIntegrationPage.vue'),
      'utf8',
    )

    expect(source).toContain('待接入')
    expect(source).toContain('HTTPS')
    expect(source).not.toMatch(/Secret|CorpSecret|AgentSecret/)
    expect(source).not.toContain('同步企微用户')
  })

  it('keeps WeCom roster operations out of user management and exposes the planned admin navigation', () => {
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

    expect(userSource).not.toContain('syncUsersApi')
    expect(userSource).not.toContain('同步企微用户')
    expect(userSource).toContain('当前已发布版本负责节点')
    expect(routerSource).toContain("path: 'reminder-config'")
    expect(routerSource).toContain("path: 'wecom-integration'")
    expect(layoutSource).toContain('时限与提醒')
    expect(layoutSource).toContain('企微接入')
  })
})
