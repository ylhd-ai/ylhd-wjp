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
})
