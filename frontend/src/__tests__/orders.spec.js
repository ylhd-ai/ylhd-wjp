import { describe, it, expect, vi, beforeEach } from 'vitest'

// Mock axios
const mockGet = vi.fn()
const mockPost = vi.fn()
vi.mock('axios', () => ({
  default: {
    create: () => ({ get: mockGet, post: mockPost, interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } } }),
  },
}))

// Dynamic import after mock
let api
beforeEach(async () => {
  vi.clearAllMocks()
  mockGet.mockResolvedValue({ data: {} })
  mockPost.mockResolvedValue({ data: {} })
  const mod = await import('../api/orders.js')
  api = mod
})

describe('orders API', () => {
  it('listOrders → GET /orders with params', async () => {
    mockGet.mockResolvedValue({ data: { items: [], total: 0 } })
    await api.listOrders({ page: 1, status: 'pending' })
    expect(mockGet).toHaveBeenCalledWith('/orders', { params: { page: 1, status: 'pending' } })
  })

  it('getOrder → GET /orders/:id', async () => {
    const order = { id: 1, order_no: 'PO-001' }
    mockGet.mockResolvedValue({ data: order })
    const r = await api.getOrder(1)
    expect(mockGet).toHaveBeenCalledWith('/orders/1')
    expect(r.data).toEqual(order)
  })

  it('createOrder → POST /orders', async () => {
    const data = { customer_name: 'ACME', amount: 1000 }
    await api.createOrder(data)
    expect(mockPost).toHaveBeenCalledWith('/orders', data)
  })

  it('approveOrder → POST /orders/:id/approve', async () => {
    const body = { action: 'approve', target_node_id: 2 }
    await api.approveOrder(1, body)
    expect(mockPost).toHaveBeenCalledWith('/orders/1/approve', body)
  })
})