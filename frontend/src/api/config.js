import api from './index'

// Users (admin)
export function getAdminUsers() { return api.get('/admin/users') }
export function updateAdminUser(id, data) { return api.put('/admin/users/' + id, data) }
// Node-level workflow configuration. Each update takes effect immediately.
export const getStageConfigs = () => api.get('/admin/config/stages')
export const updateStageConfig = (stageCode, body) => api.put(`/admin/config/stages/${stageCode}`, body)

// SLA and reminder configuration
export const getSlaRules = () => api.get('/admin/sla-rules')
export const updateSlaRule = (stageCode, body) => api.put(`/admin/sla-rules/${stageCode}`, body)
export const getReminderLogs = params => api.get('/admin/reminder-logs', { params })
