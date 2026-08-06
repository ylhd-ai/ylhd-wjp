import { describe, expect, it } from 'vitest'
import {
  buildReturnPath,
  orderListReturnPath,
  orderDetailLocation,
  resolveOrderDetailReturnTo,
} from '../utils/order-navigation.js'

describe('order detail navigation', () => {
  it('builds a detail route that carries the source page', () => {
    expect(orderDetailLocation(37, '/approval')).toEqual({
      name: 'OrderDetail',
      params: { id: 37 },
      query: { return_to: '/approval' },
    })
  })

  it('serializes populated list state into a return path', () => {
    expect(buildReturnPath('/orders', {
      search: 'ACME',
      node: 3,
      page: 2,
      page_size: 50,
      empty: null,
    })).toBe('/orders?search=ACME&node=3&page=2&page_size=50')
  })

  it('keeps order list filters and pagination in the detail return target', () => {
    expect(orderListReturnPath({
      filterType: 'pending_approval',
      search: 'ACME',
      nodeFilter: 3,
      page: 2,
      pageSize: 50,
    })).toBe('/orders?filter_type=pending_approval&search=ACME&node=3&page=2&page_size=50')
  })

  it('allows exact internal list pages as return targets', () => {
    expect(resolveOrderDetailReturnTo('/orders?page=2')).toBe('/orders?page=2')
    expect(resolveOrderDetailReturnTo('/orders/entry-history?status=pending')).toBe('/orders/entry-history?status=pending')
    expect(resolveOrderDetailReturnTo('/approval-history?page=2')).toBe('/approval-history?page=2')
  })

  it('falls back to order management for unsafe or nested targets', () => {
    expect(resolveOrderDetailReturnTo()).toBe('/orders')
    expect(resolveOrderDetailReturnTo('https://example.com')).toBe('/orders')
    expect(resolveOrderDetailReturnTo('//example.com/orders')).toBe('/orders')
    expect(resolveOrderDetailReturnTo('/orders/37')).toBe('/orders')
  })
})
