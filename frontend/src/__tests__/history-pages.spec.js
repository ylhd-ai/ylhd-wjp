import { describe, it, expect, vi } from 'vitest'
import { buildMenuOptions } from '../components/Layout.vue'
import { entryHistory, myApprovalHistory } from '../api/orders.js'

const { mockGet } = vi.hoisted(() => ({ mockGet: vi.fn() }))
vi.mock('axios', () => ({
  default: {
    create: () => ({
      get: mockGet,
      post: vi.fn(),
      interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
    }),
  },
}))

describe('history page contracts', () => {
  it('keeps entry history as an independent read-only menu entry', () => {
    expect(buildMenuOptions({ role: 'viewer', canCreateOrders: false }).map(item => item.key)).toContain('/orders/entry-history')
    expect(buildMenuOptions({ role: 'admin', canCreateOrders: true }).map(item => item.key)).not.toContain('/orders/entry-history')
  })

  it('exposes paginated entry and approval history API contracts', async () => {
    await entryHistory({ page: 1, page_size: 20 })
    expect(mockGet).toHaveBeenCalledWith('/orders/entry-history', { params: { page: 1, page_size: 20 } })
    await myApprovalHistory({ page: 1, page_size: 20 })
    expect(mockGet).toHaveBeenCalledWith('/orders/approvals/my', { params: { page: 1, page_size: 20 } })
  })
})