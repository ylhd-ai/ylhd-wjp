import api from './index'

export function listOrders(params) {
  return api.get('/orders', { params })
}
export function entryHistory(params = {}) {
  return api.get('/orders/entry-history', { params })
}

export function myApprovalHistory(params = {}) {
  return api.get('/orders/approvals/my', { params })
}
export function getOrder(id) {
  return api.get(`/orders/${id}`)
}
export function getOrderLevel(id) {
  return api.get(`/orders/${id}/level`)
}
export function getApprovalFlow(id) {
  return api.get(`/orders/${id}/approval-flow`)
}
export function getApprovalNodeDetail(id, nodeId) {
  return api.get(`/orders/${id}/approval-flow/nodes/${nodeId}/detail`)
}
export function createOrder(data) {
  return api.post('/orders', data)
}
export function approveOrder(id, data) {
  return api.post(`/orders/${id}/approve`, data)
}
export function getOrderHistory(id) {
  return api.get(`/orders/${id}/history`)
}
export function getAllowedTargets(id) {
  return api.get(`/orders/${id}/targets`)
}

export function myApprovals(params = {}) {
  return api.get('/orders/approvals/my', { params })
}
