import { describe, expect, it } from 'vitest'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { buildMenuOptions } from '../components/Layout.vue'
import { canAccessRoute } from '../router/index.js'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')

function keysFor(role) {
  return buildMenuOptions({ role, canCreateOrders: false }).flatMap(item => [
    item.key,
    ...(item.children || []).map(child => child.key),
  ])
}

describe('three role workspaces', () => {
  it('developer administrators only see technical account and status entries', () => {
    const keys = keysFor('developer_admin')
    expect(keys).toContain('/developer/users')
    expect(keys).toContain('/system-status')
    expect(keys).not.toContain('/dashboard')
    expect(keys).not.toContain('/orders')
    expect(keys).not.toContain('/users')
  })

  it('business administrators keep business management entries', () => {
    const keys = keysFor('admin')
    expect(keys).toContain('/dashboard')
    expect(keys).toContain('/orders')
    expect(keys).toContain('/users')
    expect(keys).not.toContain('/developer/users')
  })

  it('ordinary users cannot access either administration plane', () => {
    const keys = keysFor('user')
    expect(keys).not.toContain('/developer/users')
    expect(keys).not.toContain('/users')
    expect(canAccessRoute({ meta: { role: 'developer_admin' } }, { role: 'user' })).toBe(false)
    expect(canAccessRoute({ meta: { role: 'admin' } }, { role: 'user' })).toBe(false)
  })

  it('declares a developer route and keeps ERP business config in the business plane', () => {
    const source = fs.readFileSync(path.resolve(root, 'router/index.js'), 'utf8')
    expect(source).toContain("path: 'developer/users'")
    expect(source).toContain("meta: { role: 'developer_admin' }")
    expect(source).toContain("path: 'system-status'")
  })
})