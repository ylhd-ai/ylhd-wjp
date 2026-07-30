import api from './index'

export function getSummary() {
  return api.get('/dashboard/summary')
}
export function getNodeDistribution() {
  return api.get('/dashboard/node-distribution')
}
export function getAvgTime() {
  return api.get('/dashboard/avg-time')
}

/** SSE 实时推送路径 */
export function ssePath() {
  return '/dashboard/sse/stream'
}
