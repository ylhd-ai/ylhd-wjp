import api from './index'

export function listOrders(params) {
  return api.get('/orders', { params })
}
export function getOrderFilterOptions() {
  return api.get('/orders/filter-options')
}

export function myTransitionHistory(params = {}) {
  return api.get('/orders/transitions/my', { params })
}
export function getTransitionHistory(params = {}) {
  return api.get('/orders/transitions', { params })
}
export function getOrder(id) {
  return api.get(`/orders/${id}`)
}
export function createOrder(data) {
  return api.post('/orders', data)
}
export function createInquiry(data) {
  return api.post('/orders/inquiries', data, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}
export function listInquiryFiles(id) { return api.get(`/orders/${id}/files`) }
export function uploadInquiryFiles(id, data) {
  return api.post(`/orders/${id}/files`, data)
}
export function deleteInquiryFile(id, fileId) { return api.delete(`/orders/${id}/files/${fileId}`) }
export function downloadInquiryFile(id, fileId) { return api.get(`/orders/${id}/files/${fileId}/download`, { responseType: 'blob' }) }
export function downloadAllInquiryFiles(id) { return api.get('/orders/' + id + '/files/download-all', { responseType: 'blob' }) }
export function completeInquiryStage(id, payload = {}) { return api.post(`/orders/${id}/complete-stage`, payload) }
export function rejectInquiryStage(id, payload = {}) { return api.post(`/orders/${id}/reject-stage`, payload) }
export function changeOrderLifecycle(id, action, comment = '') { return api.post(`/orders/${id}/lifecycle`, { action, comment }) }
export function updateProjectNo(id, projectNo) { return api.put(`/orders/${id}/project-no`, { project_no: projectNo }) }
export function updateOrderBasicInfo(id, data) { return api.put(`/orders/${id}/basic-info`, data) }
export function getInquiryEditorConfig(id, fileId) { return api.get(`/orders/${id}/files/${fileId}/editor-config`) }
export function getInquiryEditorSessions(id) { return api.get(`/orders/${id}/editor-sessions`) }
export function getOrderHistory(id) {
  return api.get(`/orders/${id}/history`)
}

export function getOrderHistoryView(id, stageCode) {
  return api.get(`/orders/${id}/history-view`, { params: { stage_code: stageCode } })
}

export function downloadHistoryFile(id, fileId, versionId) { return api.get(`/orders/${id}/history-view/files/${fileId}/download`, { params: versionId ? { version_id: versionId } : undefined, responseType: 'blob' }) }
