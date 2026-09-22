import { describe, it, expect } from 'vitest'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const pagePath = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../pages/DashboardPage.vue')
const source = fs.readFileSync(pagePath, 'utf8')

describe('dashboard overview prototype layout', () => {
  it('renders the screenshot-aligned overview hierarchy', () => {
    expect(source).not.toContain('prototype-notice')
    expect(source).toContain('summary-grid')
    expect(source).toContain('phase-card')
    expect(source).toContain('activity-card')
    expect(source).toContain('personal-task-card')
    expect(source).toContain('各阶段订单分布')
    expect(source).toContain('最近动态')
  })

  it('makes summary, phase, and activity data navigable', () => {
    expect(source).toContain('@click="handleCardClick(card.filterKey)"')
    expect(source).toContain('@click="goOrders({ node: phase.node })"')
    expect(source).toContain('@click="goOrder(item.order_id)"')
    expect(source).toContain("router.push({ path: '/orders'")
    expect(source).toContain('orderDetailLocation')
    expect(source).toContain("router.push('/my-tasks')")
    expect(source).toContain('getPersonalTasks')
  })
})
