import api from './index'

// Users (admin)
export function getAdminUsers() { return api.get('/admin/users') }
export function updateAdminUser(id, data) { return api.put('/admin/users/' + id, data) }
export function resetAdminUserPassword(id, password) {
  return api.put('/admin/users/' + id + '/password', { password })
}

// Versioned workflow configuration
export const getWorkflowVersions = () => api.get('/admin/workflow/versions')
export const getWorkflowDraft = () => api.get('/admin/workflow/draft')
export const replaceWorkflowDraftRules = rules => api.put('/admin/workflow/draft/rules', { rules })
export const publishWorkflowDraft = () => api.post('/admin/workflow/draft/publish')

// SLA and reminder configuration
export const getSlaRules = () => api.get('/admin/sla-rules')
export const updateSlaRule = (stageCode, body) => api.put(`/admin/sla-rules/${stageCode}`, body)
export const getReminderLogs = params => api.get('/admin/reminder-logs', { params })

// WeCom is intentionally status-only until the integration phase.
export const getWeComIntegrationStatus = () => api.get('/admin/wecom/status')
