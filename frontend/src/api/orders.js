import api from './index'

export function listOrders(params) {
  return api.get('/orders', { params })
}
export function myWorkflowTasks() {
  return api.get('/orders/tasks/my')
}
export function entryHistory(params = {}) {
  return api.get('/orders/entry-history', { params })
}

export function myApprovalHistory(params = {}) {
  return api.get('/orders/approvals/my', { params })
}
export function myTransitionHistory(params = {}) {
  return api.get('/orders/transitions/my', { params })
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
export function createInquiry(data) {
  return api.post('/orders/inquiries', data, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}
export function listInquiryFiles(id) { return api.get(`/orders/${id}/files`) }
export function uploadInquiryFiles(id, data) {
  return api.post(`/orders/${id}/files`, data, { headers: { 'Content-Type': 'multipart/form-data' } })
}
export function deleteInquiryFile(id, fileId) { return api.delete(`/orders/${id}/files/${fileId}`) }
export function downloadInquiryFile(id, fileId) { return api.get(`/orders/${id}/files/${fileId}/download`, { responseType: 'blob' }) }
export function completeInquiryStage(id) { return api.post(`/orders/${id}/complete-stage`) }
export function rejectInquiryStage(id, comment) { return api.post(`/orders/${id}/reject-stage`, { comment }) }
export function changeOrderLifecycle(id, action, comment = '') { return api.post(`/orders/${id}/lifecycle`, { action, comment }) }
export function updateProjectNo(id, projectNo) { return api.put(`/orders/${id}/project-no`, { project_no: projectNo }) }
export function getInquiryEditorConfig(id, fileId) { return api.get(`/orders/${id}/files/${fileId}/editor-config`) }
export function getInquiryEditorSessions(id) { return api.get(`/orders/${id}/editor-sessions`) }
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
