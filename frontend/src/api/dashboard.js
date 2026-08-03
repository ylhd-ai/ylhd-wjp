import api from './index'

export function getOverview() {
  return api.get('/dashboard/overview')
}

export function getSummary() {
  return api.get('/dashboard/summary')
}
export function getNodeDistribution() {
  return api.get('/dashboard/node-distribution')
}
export function getAvgTime() {
  return api.get('/dashboard/avg-time')
}
export function getRiskOrders(params = {}) {
  return api.get('/dashboard/risk-orders', { params })
}
export function getRecentActivity(params = {}) {
  return api.get('/dashboard/recent-activity', { params })
}

/** SSE 实时推送路径 */
export function ssePath() {
  return '/dashboard/sse/stream'
}
