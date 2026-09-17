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
})
