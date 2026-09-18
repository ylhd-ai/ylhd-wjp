import api from './index'

export function getErpCandidates(id) { return api.get(`/orders/${id}/erp/candidates`) }
export function bindErpSalesOrder(id, payload) { return api.post(`/orders/${id}/erp/bind`, payload) }
export function getErpDetail(id) { return api.get(`/orders/${id}/erp/detail`) }
export function refreshErpSync(id) { return api.post(`/orders/${id}/erp/refresh`) }
