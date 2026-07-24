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

/** 获取近 7 天趋势数据，各字段为 [d1..d7] 数组 */
export function getTrend() {
  return api.get('/dashboard/trend')
}

/** SSE 实时推送路径 */
export function ssePath() {
  return '/dashboard/sse/stream'
}
